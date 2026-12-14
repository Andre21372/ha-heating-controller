"""Read-only discovery and measured values from an authenticated HomeKit bridge."""
from math import isfinite

_SUFFIX = '-0000-1000-8000-0026BB765291'
_FIELDS = {
    '4A': {'11': 'temperature', '35': 'target', '10': 'humidity',
           '0F': 'heating_state', '33': 'target_state'},
    '8A': {'11': 'temperature'},
    '82': {'10': 'humidity'},
    '96': {'68': 'battery'},
}
_LIMITS = {'temperature': (-50, 100), 'target': (0, 100),
           'humidity': (0, 100), 'battery': (0, 100),
           'heating_state': (0, 2), 'target_state': (0, 3)}


def short_type(value):
    value = value.upper()
    if value.endswith(_SUFFIX):
        value = value[:-len(_SUFFIX)]
    return value.lstrip('0')


def discover_accessories(accessories):
    """Keep AID/service IID identity; never guess room grouping by name."""
    result = []
    for accessory in accessories:
        aid = accessory['aid']
        metadata = {}
        services = []
        for service in accessory.get('services', []):
            kind = short_type(service['type'])
            if kind == '3E':
                for char in service.get('characteristics', []):
                    metadata[short_type(char['type'])] = char.get('value')
                continue
            if kind not in _FIELDS:
                continue
            fields = {}
            for char in service.get('characteristics', []):
                field = _FIELDS[kind].get(short_type(char['type']))
                if field is not None and 'pr' in char.get('perms', []):
                    fields[field] = (aid, char['iid'])
            if fields:
                services.append({'aid': aid, 'iid': service['iid'],
                                 'kind': kind, 'fields': fields})
        if services:
            for service in services:
                service.update(name=metadata.get('23'), serial=metadata.get('30'),
                               model=metadata.get('21'))
            result.extend(services)
    return result


def measured_values(service, response):
    """Keep unknown/status failures explicit; never turn heat state into power."""
    result = {}
    for field, address in service['fields'].items():
        item = response.get(address, {})
        value = item.get('value')
        lo, hi = _LIMITS[field]
        if (item.get('status', 0) != 0 or isinstance(value, bool)
                or not isinstance(value, (int, float)) or not isfinite(value)
                or not lo <= value <= hi):
            value = None
        elif field.endswith('_state') and value != int(value):
            value = None
        result[field] = value
    return result
