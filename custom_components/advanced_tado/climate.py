"""Virtual preview thermostat, never forwards a climate command."""
from datetime import timedelta
from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature, HVACMode, HVACAction
from homeassistant.const import UnitOfTemperature, ATTR_TEMPERATURE
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.util import dt as dt_util
from .tado.local import snapshot
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from .bridge_service import BRIDGE_UPDATED
from .external import observe_external
from .priority import read_priorities
from .forecast_events import observe_forecast
from .preheat_runtime import room_preheat
from .household import household_outdoor

async def async_setup_entry(hass, entry, async_add_entities):
    if entry.data.get('kind') == 'direct_room':
        manager = hass.data['advanced_tado']['_direct_manager']
        async_add_entities([DirectObservedClimate(entry, manager),
                            DirectPreviewClimate(entry, hass.data['advanced_tado'][entry.entry_id], manager)])
        return
    async_add_entities([PreviewClimate(entry, hass.data['advanced_tado'][entry.entry_id])])

class PreviewClimate(ClimateEntity):
    _attr_should_poll = False
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT, HVACMode.OFF]
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.PRESET_MODE
    _attr_preset_modes = ['schedule','manual']
    _attr_min_temp = 5
    _attr_max_temp = 25
    _attr_target_temperature_step = 0.5
    _enable_turn_on_off_backwards_compatibility = False
    def __init__(self, entry, runtime):
        self.data = entry.data
        self.runtime = runtime
        self.preheat = None
        self._attr_unique_id = entry.entry_id + '_virtual_preview'
        self._attr_name = 'Tado preview ' + entry.title

    @property
    def current_temperature(self):
        return (snapshot(self.hass.states.get(self.data['thermostat'])) or {}).get('temperature')

    @property
    def target_temperature(self):
        return self.runtime.result[2] if self.runtime.result else None

    @property
    def hvac_mode(self):
        return HVACMode.OFF if self.runtime.controller.state.mode == 'off' else HVACMode.HEAT

    @property
    def preset_mode(self):
        return 'manual' if self.runtime.controller.state.mode == 'manual' else 'schedule'

    @property
    def extra_state_attributes(self):
        s = self.runtime.controller.state
        return {'advanced_tado_virtual': True, 'entry_key':self._attr_unique_id.removesuffix('_virtual_preview'), 'room':self.data['name'], 'preview_only':True, 'preheat':self.preheat, 'override_deadline':s.deadline, 'planned_action':self.runtime.result[1] if self.runtime.result else None, 'schedule_blocks':[{'weekday':b.weekday,'minute':b.minute,'temperature':b.temperature} for b in s.blocks]}

    async def refresh(self, event=None):
        window = self.hass.states.get(self.data.get('window',''))
        opened = False if not self.data.get('window') else (window.state == 'on' if window and window.state in ('on','off') else None)
        priorities = read_priorities(self.hass.states, self.data)
        now = dt_util.now()
        await self.runtime.update(now,snapshot(self.hass.states.get(self.data['thermostat'])),opened,**priorities)
        if await observe_external(self.runtime.controller,event,self.data['thermostat'],now,opened,**priorities):
            await self.runtime.update(now,snapshot(self.hass.states.get(self.data['thermostat'])),opened,**priorities)
        # A timer or virtual service refresh is not a new physical measurement.
        await observe_forecast(self.runtime.forecast,event,self.data['thermostat'],
                               outdoor_temperature=household_outdoor(self.hass.states),
                               eligible=opened is False and not any(priorities.values()))
        # Recommendation only: never change the virtual or physical target.
        source = snapshot(self.hass.states.get(self.data['thermostat']))
        self.preheat = room_preheat(self.runtime,now,source,
                                    outdoor_temperature=household_outdoor(self.hass.states),
                                    eligible=opened is False and not any(priorities.values())
                                    and self.runtime.controller.state.mode == 'schedule')
        self.async_write_ha_state()

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(async_track_state_change_event(self.hass,[self.data[k] for k in ('thermostat','window','away','vacation','boost') if self.data.get(k)],self.refresh))
        self.async_on_remove(async_track_time_interval(self.hass,self.refresh,timedelta(seconds=30)))
        await self.refresh()

    async def async_set_temperature(self, **kwargs):
        if ATTR_TEMPERATURE not in kwargs:
            raise ValueError('Temperature required')
        await self.runtime.manual(kwargs[ATTR_TEMPERATURE],dt_util.now())
        await self.refresh()

    async def async_set_hvac_mode(self, hvac_mode):
        if hvac_mode not in self.hvac_modes:
            raise ValueError('Unsupported mode')
        await self.runtime.mode('off' if hvac_mode == HVACMode.OFF else 'schedule',dt_util.now())
        await self.refresh()

    async def async_set_preset_mode(self, preset_mode):
        if preset_mode == 'schedule':
            await self.runtime.mode('schedule',dt_util.now())
        elif preset_mode == 'manual':
            await self.runtime.manual(self.target_temperature or self.runtime.controller.state.manual,dt_util.now())
        else:
            raise ValueError('Unsupported preset')
        await self.refresh()

    async def async_set_preview_schedule(self, blocks):
        try:
            await self.runtime.schedule(blocks,dt_util.now())
        except (ValueError,TypeError) as err:
            raise ServiceValidationError(str(err)) from err
        await self.refresh()

    async def async_set_preview_override(self, temperature, duration):
        try:
            await self.runtime.manual(temperature,dt_util.now(),duration)
        except (ValueError,TypeError) as err:
            raise ServiceValidationError(str(err)) from err
        await self.refresh()


class DirectObservedClimate(ClimateEntity):
    """Expose observed thermostat state, without forwarding any command."""
    _attr_should_poll = False
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT, HVACMode.OFF]
    _attr_supported_features = ClimateEntityFeature(0)
    _enable_turn_on_off_backwards_compatibility = False

    def __init__(self, entry, manager):
        self._entry_id = entry.entry_id
        self._manager = manager
        self._room_name = entry.title
        self._attr_unique_id = entry.entry_id + '_direct_observed'
        self._attr_name = 'Tado observed ' + entry.title

    @property
    def available(self):
        return self._manager.snapshot(self._entry_id) is not None

    @property
    def current_temperature(self):
        return (self._manager.snapshot(self._entry_id) or {}).get('temperature')

    @property
    def target_temperature(self):
        return (self._manager.snapshot(self._entry_id) or {}).get('target')

    @property
    def current_humidity(self):
        return (self._manager.snapshot(self._entry_id) or {}).get('humidity')

    @property
    def hvac_mode(self):
        return {'heat': HVACMode.HEAT, 'off': HVACMode.OFF}.get(
            (self._manager.snapshot(self._entry_id) or {}).get('mode'))

    @property
    def hvac_action(self):
        observed = self._manager.snapshot(self._entry_id)
        if observed is None:
            return None
        if observed['heating'] is True:
            return HVACAction.HEATING
        if observed['heating'] is False:
            return HVACAction.OFF if observed['mode'] == 'off' else HVACAction.IDLE
        return None

    @property
    def extra_state_attributes(self):
        return {'advanced_tado_direct': True, 'entry_key': self._entry_id,
                'room': self._room_name, 'read_only': True,
                'observed_target': self.target_temperature}

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(async_dispatcher_connect(
            self.hass, BRIDGE_UPDATED, self.async_write_ha_state))

    async def async_set_hvac_mode(self, hvac_mode):
        raise ServiceValidationError('Local observed thermostat is read-only')

    async def async_set_temperature(self, **kwargs):
        raise ServiceValidationError('Local observed thermostat is read-only')

    async def async_set_preview_schedule(self, blocks):
        raise ServiceValidationError('Local observed thermostat is read-only')

    async def async_set_preview_override(self, temperature, duration):
        raise ServiceValidationError('Local observed thermostat is read-only')


class DirectPreviewClimate(PreviewClimate):
    """Persist virtual plans independently of the observed physical thermostat."""

    def __init__(self, entry, runtime, manager):
        super().__init__(entry, runtime)
        self.data = {**entry.data, 'name': entry.title}
        self._entry_id = entry.entry_id
        self._manager = manager

    @property
    def current_temperature(self):
        return (self._manager.snapshot(self._entry_id) or {}).get('temperature')

    async def maintain_learning(self, now):
        await self.runtime.forecast.weather.prune(now.timestamp())

    async def observe_bridge(self):
        # Only bridge polling notifications, not virtual service or timer refreshes,
        # can supply new evidence. Unknown observations invalidate continuity.
        actual = dict(self._manager.snapshot(self._entry_id) or {})
        actual['outdoor_temperature'] = household_outdoor(self.hass.states)
        heating = actual.get('heating')
        await self.runtime.forecast.update(dt_util.utcnow().timestamp(), actual,
            eligible=actual.get('mode') == 'heat' and type(heating) is bool,
            heating=heating)
        await self.refresh()

    async def refresh(self, event=None):
        now = dt_util.now()
        actual = self._manager.snapshot(self._entry_id)
        await self.runtime.update(now, actual)
        self.preheat = room_preheat(self.runtime, now, actual,
            eligible=actual is not None and self.runtime.controller.state.mode == 'schedule',
            outdoor_temperature=household_outdoor(self.hass.states))
        self.async_write_ha_state()

    async def async_added_to_hass(self):
        await ClimateEntity.async_added_to_hass(self)
        self.async_on_remove(async_dispatcher_connect(self.hass, BRIDGE_UPDATED, self.observe_bridge))
        self.async_on_remove(async_track_time_interval(self.hass, self.maintain_learning, timedelta(hours=24)))
        self.async_on_remove(async_track_time_interval(self.hass, self.refresh, timedelta(seconds=30)))
        await self.refresh()
