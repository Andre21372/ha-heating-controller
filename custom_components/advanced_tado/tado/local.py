"""Read-only adapter over Home Assistant's built-in HomeKit Device entities."""
def discover(entries, get_device):
    """Select Tado HomeKit climate entries using the registry lookup API."""
    result=[]
    for entry in entries:
        if entry.domain != 'climate' or entry.platform != 'homekit_controller' or entry.disabled_by or entry.device_id is None:
            continue
        device=get_device(entry.device_id)
        if device and 'tado' in (device.manufacturer or '').casefold():
            result.append(entry.entity_id)
    return sorted(set(result))

def snapshot(state):
    if state is None or state.state in ('unknown','unavailable'): return None
    attrs=state.attributes
    return {'temperature':attrs.get('current_temperature'),'target':attrs.get('temperature'),'mode':state.state,'humidity':attrs.get('current_humidity')}


class LocalTransport:
    """Explicitly enabled transport, restricted to discovered Tado HomeKit devices.

    Not automatically invoked by this development release.
    """
    def __init__(self, hass, entity_id, allowed, *, enabled=False):
        self.hass, self.entity_id, self.allowed, self.enabled = hass, entity_id, allowed, enabled

    async def __call__(self, action, value, context_id=None):
        if not self.enabled or self.entity_id not in self.allowed():
            raise RuntimeError('Local control not authorized')
        state = self.hass.states.get(self.entity_id)
        if snapshot(state) is None:
            raise RuntimeError('Local thermostat unavailable')
        options = {'blocking': True}
        if context_id is not None:
            from homeassistant.core import Context
            options['context'] = Context(id=context_id)
        if action == 'off':
            await self.hass.services.async_call('climate','set_hvac_mode',{'entity_id':self.entity_id,'hvac_mode':'off'},**options)
        elif action == 'heat':
            from ..controller import temperature
            value=temperature(value)
            await self.hass.services.async_call('climate','set_temperature',{'entity_id':self.entity_id,'temperature':value,'hvac_mode':'heat'},**options)
        else:
            raise ValueError('Unsupported action')
