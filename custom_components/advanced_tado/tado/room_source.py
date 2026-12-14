"""Explicit local room mapping for the passive heating engine."""

def room_snapshot(observation, identity, now, max_age=120):
    """Translate a fresh selected thermostat service; reject absent/ambiguous data."""
    if observation is None or not 0 <= now - observation['observed_at'] <= max_age:
        return None
    matches = [row for row in observation['services']
               if (row['aid'], row['iid']) == identity and row['kind'] == '4A']
    if len(matches) != 1:
        return None
    values = matches[0]['values']
    mode = {0: 'off', 1: 'heat'}.get(values.get('target_state'))
    if values.get('temperature') is None or mode is None:
        return None
    return {'temperature': values['temperature'], 'target': values.get('target'),
            'humidity': values.get('humidity'), 'mode': mode,
            'heating': {0: False, 1: True}.get(values.get('heating_state'))}
