"""Read-only room status for the bundled dashboard."""
from homeassistant.components.sensor import SensorEntity
from homeassistant.const import UnitOfTemperature
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from .bridge_service import BRIDGE_UPDATED
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.core import callback
from datetime import timedelta
from homeassistant.helpers.event import async_track_time_interval
from .mapping import zone_snapshot
from .household import household_outdoor
from .battery import battery_status, LOW_BATTERY, tado_battery_device_ids
from .battery_alerts import BatteryAlerts, mobile_services
from homeassistant.helpers.storage import Store
from homeassistant.exceptions import HomeAssistantError
import logging

_LOGGER=logging.getLogger(__name__)
from homeassistant.helpers import entity_registry, device_registry

async def async_setup_entry(hass, entry, async_add_entities):
    if entry.data.get('kind') == 'direct_room':
        manager = hass.data['advanced_tado']['_direct_manager']
        async_add_entities([DirectRoomSensor(entry, manager), DirectRoomReadout(entry, manager)])
        return
    if entry.data.get('kind') == 'household':
        async_add_entities([HouseholdPreview(entry)])
        return
    async_add_entities([RoomPreview(entry)])

class RoomPreview(SensorEntity):
    _attr_should_poll = False
    _attr_icon = 'mdi:radiator'
    def __init__(self, entry):
        self.data = {**entry.data, **entry.options}
        self.entry_key = entry.entry_id
        self.cloud_data = None
        self._attr_unique_id = entry.entry_id + '_preview'
        self._attr_name = 'Advanced heating preview ' + entry.title
    def battery_entities(self):
        registry=entity_registry.async_get(self.hass)
        thermostat=registry.async_get(self.data['thermostat'])
        device_ids=tado_battery_device_ids(self.data.get('battery_devices',[]), device_registry.async_get(self.hass).async_get)
        if thermostat is not None and thermostat.device_id is not None:
            device_ids.add(thermostat.device_id)
        return sorted({entry.entity_id for device_id in device_ids
                for entry in entity_registry.async_entries_for_device(registry,device_id)
                if entry.domain=='sensor' and entry.original_device_class=='battery' and entry.disabled_by is None})

    def batteries(self):
        registry=entity_registry.async_get(self.hass)
        devices=device_registry.async_get(self.hass)
        records=[]
        for entity_id in self.battery_entities():
            entry=registry.async_get(entity_id)
            device=devices.async_get(entry.device_id)
            state=self.hass.states.get(entity_id)
            records.append((entity_id,entry.name or entry.original_name or entity_id,
                            device.serial_number if device else None,
                            state.state if state else None))
        return battery_status(records,self.data.get('battery_threshold',LOW_BATTERY))

    @property
    def native_value(self):
        state = self.hass.states.get(self.data['thermostat'])
        return state.state if state else 'unavailable'
    @property
    def extra_state_attributes(self):
        state = self.hass.states.get(self.data['thermostat'])
        window = self.hass.states.get(self.data.get('window', ''))
        humidity = self.hass.states.get(self.data.get('humidity', ''))
        attrs = state.attributes if state else {}
        priorities = {key:self.hass.states.get(self.data.get(key,'')) for key in ('away','vacation','boost')}
        priority_attrs = {key:value.state if value else None for key,value in priorities.items()}
        return {'advanced_tado_preview': True, 'outdoor_temperature':household_outdoor(self.hass.states), 'entry_key':self.entry_key, 'room': self.data['name'], 'current_temperature': attrs.get('current_temperature'), 'target_temperature': attrs.get('temperature'), 'humidity': humidity.state if humidity else None, 'window': window.state if window else None, 'hvac_action': attrs.get('hvac_action'), 'cloud': self.cloud_data, 'batteries':self.batteries(), 'device_available':state is not None and state.state not in ('unknown','unavailable'), **priority_attrs}
    async def check_battery_alerts(self,now=None):
        for channel, alerts in self.alerts.items():
            await self.deliver_battery_alerts(channel,alerts)

    async def deliver_battery_alerts(self,channel,alerts):
        async def deliver(record):
            serial=record['serial'] or '—'
            message=f"{self.data['name']} · {record['name']} · {serial} · {record['percentage']:g}%"
            if channel == 'persistent':
                await self.hass.services.async_call('persistent_notification','create',
                    {'title':'Tado battery','message':message,'notification_id':f"advanced_tado_{self.entry_key}_{record['alert_key']}"},blocking=True)
            else:
                await self.hass.services.async_call('notify',channel,{'title':'Tado battery','message':message},blocking=True)
        try:
            registry=entity_registry.async_get(self.hass)
            records=[{**record,'alert_key':registry.async_get(record['entity_id']).id}
                     for record in self.batteries()]
            await alerts.update(records,self.data.get('battery_threshold',LOW_BATTERY),deliver)
        except (HomeAssistantError,OSError) as err:
            _LOGGER.warning('Battery notification not completed: %s',err)

    async def async_added_to_hass(self):
        channels=mobile_services(self.data.get('battery_mobile_recipients',[]))
        if self.data.get('battery_notifications',False):
            channels.insert(0,'persistent')
        if channels:
            self.alerts={}
            for channel in dict.fromkeys(channels):
                suffix='' if channel=='persistent' else f'.{channel}'
                alerts=BatteryAlerts(Store(self.hass,1,f'advanced_tado.battery_alerts.{self.entry_key}{suffix}',private=True))
                await alerts.load()
                self.alerts[channel]=alerts
            self.async_on_remove(async_track_time_interval(self.hass,self.check_battery_alerts,timedelta(minutes=15)))
            await self.check_battery_alerts()
        @callback
        def changed(event):
            self.async_write_ha_state()
            if channels:
                self.hass.async_create_task(self.check_battery_alerts())
        sources={self.data[k] for k in ('thermostat','window','humidity','away','vacation','boost') if self.data.get(k)}
        tracked=sources|set(self.battery_entities())
        unsubscribe=async_track_state_change_event(self.hass, sorted(tracked), changed)

        @callback
        def registry_changed(event):
            nonlocal tracked, unsubscribe
            updated=sources|set(self.battery_entities())
            if updated != tracked:
                unsubscribe()
                tracked=updated
                unsubscribe=async_track_state_change_event(self.hass, sorted(tracked), changed)
            # Metadata changes can affect labels even without a new entity ID.
            changed(event)

        @callback
        def stop_tracking():
            unsubscribe()

        @callback
        def household_changed(event):
            if any(state is not None and state.attributes.get('advanced_tado_household') is True
                   for state in (event.data.get('old_state'),event.data.get('new_state'))):
                self.async_write_ha_state()

        self.async_on_remove(self.hass.bus.async_listen('state_changed',household_changed))
        self.async_on_remove(stop_tracking)
        self.async_on_remove(self.hass.bus.async_listen(entity_registry.EVENT_ENTITY_REGISTRY_UPDATED, registry_changed))
        self.async_on_remove(self.hass.bus.async_listen(device_registry.EVENT_DEVICE_REGISTRY_UPDATED, registry_changed))

        if self.data.get('cloud_entry'):
            async def refresh(now=None):
                runtime = self.hass.data.get('advanced_tado', {}).get(self.data['cloud_entry'])
                account = self.hass.config_entries.async_get_entry(self.data['cloud_entry'])
                try:
                    if runtime is None or account is None:
                        self.cloud_data = None
                    else:
                        self.cloud_data = zone_snapshot(await runtime.read(f"/homes/{account.data['home_id']}/zoneStates"), self.data['zone_id'])
                except Exception:
                    self.cloud_data = None
                self.async_write_ha_state()
            self.async_on_remove(async_track_time_interval(self.hass, refresh, timedelta(hours=1)))

class HouseholdPreview(SensorEntity):
    """Read-only shared household context; no control or cloud requests."""
    _attr_should_poll=False
    _attr_icon='mdi:home-thermometer'
    _attr_name='Advanced Tado household'
    _attr_native_value='configured'

    def __init__(self,entry):
        self._attr_unique_id=entry.entry_id+'_household'
        # An empty options mapping intentionally clears sources after the first
        # options save. Initial sources live in options only (see config flow).
        self.sources=dict(entry.options)

    @property
    def extra_state_attributes(self):
        outdoor=self.hass.states.get(self.sources.get('outdoor_temperature',''))
        presence=self.hass.states.get(self.sources.get('presence',''))
        return {
            'advanced_tado_household':True,
            'outdoor_temperature':outdoor.state if outdoor else None,
            'outdoor_unit':outdoor.attributes.get('unit_of_measurement') if outdoor else None,
            'presence':presence.state if presence else None,
        }

    async def async_added_to_hass(self):
        @callback
        def changed(event):
            self.async_write_ha_state()
        if self.sources:
            self.async_on_remove(async_track_state_change_event(self.hass,list(self.sources.values()),changed))


class DirectRoomSensor(SensorEntity):
    """Measured-only temperature, unavailable without a fresh observation."""
    _attr_should_poll = False
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_device_class = "temperature"

    def __init__(self, entry, manager):
        self._entry_id = entry.entry_id
        self._room_name = entry.title
        self._manager = manager
        self._attr_unique_id = entry.entry_id + '_direct_temperature'
        self._attr_name = 'Tado local ' + entry.title

    @property
    def available(self):
        return self._manager.snapshot(self._entry_id) is not None

    @property
    def native_value(self):
        return (self._manager.snapshot(self._entry_id) or {}).get('temperature')

    @property
    def extra_state_attributes(self):
        observed = self._manager.snapshot(self._entry_id) or {}
        return {**observed, 'advanced_tado_direct': True, 'entry_key': self._entry_id,
                'room': self._room_name, 'current_temperature': observed.get('temperature'),
                'target_temperature': observed.get('target'),
                'device_available': self.available, 'read_only': True}

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(async_dispatcher_connect(
            self.hass, BRIDGE_UPDATED, self.async_write_ha_state))


class DirectRoomReadout(SensorEntity):
    """Stable dashboard metadata, even when the measured sensor is unavailable."""
    _attr_should_poll = False
    _attr_icon = 'mdi:radiator'

    def __init__(self, entry, manager):
        self._entry_id = entry.entry_id
        self._room_name = entry.title
        self._manager = manager
        self._attr_unique_id = entry.entry_id + '_direct_readout'
        self._attr_name = 'Tado direct status ' + entry.title

    @property
    def native_value(self):
        return 'connected' if self._manager.snapshot(self._entry_id) is not None else 'disconnected'

    @property
    def extra_state_attributes(self):
        observed = self._manager.snapshot(self._entry_id)
        values = observed or {}
        return {'advanced_tado_direct_readout': True, 'entry_key': self._entry_id,
                'room': self._room_name, 'outdoor_temperature': household_outdoor(self.hass.states),
                'current_temperature': values.get('temperature'),
                'target_temperature': values.get('target'), 'humidity': values.get('humidity'),
                'heating': values.get('heating'), 'mode': values.get('mode'),
                'device_available': observed is not None, 'read_only': True}

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(async_dispatcher_connect(
            self.hass, BRIDGE_UPDATED, self.async_write_ha_state))
