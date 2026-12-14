"""Virtual preview thermostat, never forwards a climate command."""
from datetime import timedelta
from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature, HVACMode
from homeassistant.const import UnitOfTemperature, ATTR_TEMPERATURE
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.util import dt as dt_util
from .tado.local import snapshot
from .controller import temperature

async def async_setup_entry(hass, entry, async_add_entities):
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
        return {'advanced_tado_virtual': True, 'entry_key':self._attr_unique_id.removesuffix('_virtual_preview'), 'room':self.data['name'], 'preview_only':True, 'override_deadline':s.deadline, 'planned_action':self.runtime.result[1] if self.runtime.result else None, 'schedule_blocks':[{'weekday':b.weekday,'minute':b.minute,'temperature':b.temperature} for b in s.blocks]}

    async def refresh(self, event=None):
        window = self.hass.states.get(self.data.get('window',''))
        opened = False if not self.data.get('window') else (window.state == 'on' if window and window.state in ('on','off') else None)
        now = dt_util.now()
        await self.runtime.update(now,snapshot(self.hass.states.get(self.data['thermostat'])),opened)
        # Only source setpoint changes, not periodic readings or reconnects.
        if getattr(event, 'data', {}).get('entity_id') == self.data['thermostat']:
            old = snapshot(event.data.get('old_state'))
            new_state = event.data.get('new_state')
            new = snapshot(new_state)
            if old and new and old['target'] != new['target'] and new['mode'] == 'heat':
                try:
                    value = temperature(new['target'])
                except ValueError:
                    value = None
                if value is not None:
                    if await self.runtime.controller.external(value,event.time_fired,now,window=opened,context_id=new_state.context.id,parent_id=new_state.context.parent_id):
                        await self.runtime.update(now,new,opened)
        self.async_write_ha_state()

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(async_track_state_change_event(self.hass,[self.data[k] for k in ('thermostat','window') if self.data.get(k)],self.refresh))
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
