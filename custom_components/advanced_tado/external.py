"""Pure event adapter; independent of HA imports and never writes hardware."""
from .controller import temperature
from .tado.local import snapshot

async def observe_external(controller,event,entity_id,now,window=False,*,away=False,vacation=False,boost=False):
    """Accept only a changed valid target from the configured available source."""
    if getattr(event,'data',{}).get('entity_id') != entity_id:
        return False
    old = snapshot(event.data.get('old_state'))
    new_state = event.data.get('new_state')
    new = snapshot(new_state)
    if not old or not new or old['target'] == new['target'] or new['mode'] != 'heat':
        return False
    # A missing previous setpoint is not evidence of a manual adjustment.
    try:
        temperature(old['target'])
        value = temperature(new['target'])
    except ValueError:
        return False
    return await controller.external(value,event.time_fired,now,window=window,away=away,vacation=vacation,boost=boost,
        context_id=new_state.context.id,parent_id=new_state.context.parent_id)
