"""Read optional HA binary priority inputs without any side effects."""
def read_priorities(states, config):
    result = {}
    for key in ('away', 'vacation', 'boost'):
        entity_id = config.get(key)
        state = states.get(entity_id) if entity_id else None
        # Unavailable configured away/vacation inputs must not invent absence.
        # Unknown boost must never request extra heat. Inputs are advisory in preview.
        result[key] = state is not None and state.state == 'on'
    return result
