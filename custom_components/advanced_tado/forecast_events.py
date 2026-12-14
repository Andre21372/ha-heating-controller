"""Adapt fresh HA source events to the passive forecast observer."""
from .tado.local import snapshot

async def observe_forecast(observer, event, entity_id, *, eligible, outdoor_temperature=None):
    # HA interval callbacks pass a datetime, not a state-change event.
    if getattr(event, 'data', None) is None:
        return
    if event.data.get('entity_id') != entity_id:
        # Priority/window changes invalidate continuity, never supply a sample.
        if not eligible:
            await observer.update(event.time_fired.timestamp(), {}, eligible=False, heating=None)
        return
    state = event.data.get('new_state')
    actual = snapshot(state)
    if actual is None:
        await observer.update(event.time_fired.timestamp(), {}, eligible=False, heating=None)
        return
    if outdoor_temperature is not None:
        actual['outdoor_temperature']=outdoor_temperature
    action = state.attributes.get('hvac_action')
    heating = {'heating':True,'idle':False,'off':False}.get(action)
    await observer.update(event.time_fired.timestamp(),actual,
                          eligible=eligible and actual['mode']=='heat' and heating is not None,
                          heating=heating)
