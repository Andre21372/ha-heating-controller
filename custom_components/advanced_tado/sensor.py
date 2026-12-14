"""Read-only room status for the bundled dashboard."""
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.core import callback
from datetime import timedelta
from homeassistant.helpers.event import async_track_time_interval
from .mapping import zone_snapshot
from .battery import battery_status
from homeassistant.helpers import entity_registry, device_registry

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([RoomPreview(entry)])

class RoomPreview(SensorEntity):
    _attr_should_poll = False
    _attr_icon = 'mdi:radiator'
    def __init__(self, entry):
        self.data = entry.data
        self.entry_key = entry.entry_id
        self.cloud_data = None
        self._attr_unique_id = entry.entry_id + '_preview'
        self._attr_name = 'Advanced heating preview ' + entry.title
    def battery_entities(self):
        registry=entity_registry.async_get(self.hass)
        thermostat=registry.async_get(self.data['thermostat'])
        if thermostat is None or thermostat.device_id is None:
            return []
        return [entry.entity_id for entry in entity_registry.async_entries_for_device(registry,thermostat.device_id)
                if entry.domain=='sensor' and entry.original_device_class=='battery' and entry.disabled_by is None]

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
        return battery_status(records)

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
        return {'advanced_tado_preview': True, 'entry_key':self.entry_key, 'room': self.data['name'], 'current_temperature': attrs.get('current_temperature'), 'target_temperature': attrs.get('temperature'), 'humidity': humidity.state if humidity else None, 'window': window.state if window else None, 'hvac_action': attrs.get('hvac_action'), 'cloud': self.cloud_data, 'batteries':self.batteries(), 'device_available':state is not None and state.state not in ('unknown','unavailable'), **priority_attrs}
    async def async_added_to_hass(self):
        @callback
        def changed(event):
            self.async_write_ha_state()
        self.async_on_remove(async_track_state_change_event(self.hass, [self.data[k] for k in ('thermostat','window','humidity','away','vacation','boost') if self.data.get(k)]+self.battery_entities(), changed))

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
