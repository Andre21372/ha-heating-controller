"""Explicit, stable cloud-zone links; never infer a mapping from a room name."""
def zones(payload):
    if not isinstance(payload, list):
        raise ValueError('invalid zone list')
    return {str(z['id']): str(z['name']) for z in payload if isinstance(z, dict) and type(z.get('id')) is int and z.get('type') == 'HEATING' and isinstance(z.get('name'), str)}

def homes(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get('homes'), list):
        raise ValueError('invalid home list')
    return {str(h['id']): str(h['name']) for h in payload['homes'] if isinstance(h, dict) and type(h.get('id')) is int and isinstance(h.get('name'), str)}

def zone_snapshot(payload, zone_id):
    if not isinstance(payload, dict): return None
    states = payload.get('zoneStates')
    if not isinstance(states, dict): return None
    state = states.get(str(zone_id))
    if not isinstance(state, dict): return None
    activity = state.get('activityDataPoints') or {}
    power = activity.get('heatingPower') if isinstance(activity, dict) else None
    heat = power.get('percentage') if isinstance(power, dict) else None
    return {'heat_percentage': heat if type(heat) in (int,float) and 0 <= heat <= 100 else None, 'open_window': bool(state.get('openWindow')) if 'openWindow' in state else None}
