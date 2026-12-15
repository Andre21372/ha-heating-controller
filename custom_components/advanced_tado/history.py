"""Normalize recorder state history without inventing readings."""
from math import isfinite

PERIODS = {'24h': 86400, '7d': 604800, '30d': 2592000}
METRICS = {'current_temperature': (-50, 80), 'target_temperature': (5, 25),
           'humidity': (0, 100), 'heat_percentage': (0, 100)}

def period_start(end, period):
    return end - PERIODS[period]

def reading(value, low, high):
    if isinstance(value, bool):
        return None
    try:
        value = float(value)
    except (ValueError, TypeError):
        return None
    if not isfinite(value) or not low <= value <= high:
        return None
    return value

def normalize_history(rows, start, end):
    """Rows are (UTC epoch seconds, room status attributes); retain explicit gaps."""
    if not isfinite(start) or not isfinite(end) or start >= end:
        raise ValueError('Invalid history interval')
    samples = {}
    for stamp, attrs in rows:
        if not isfinite(stamp) or stamp > end:
            continue
        values = {key: reading(attrs.get(key), *limits)
                  for key, limits in METRICS.items()}
        if 'heating' in attrs:
            heating = attrs['heating']
            values['heating'] = heating if type(heating) is bool else None
        cloud = attrs.get('cloud')
        if isinstance(cloud, dict):
            values['heat_percentage'] = reading(cloud.get('heat_percentage'), 0, 100)
        samples[stamp] = values
    # Carry the last recorded state at or before the range boundary, if present.
    previous = [stamp for stamp in samples if stamp <= start]
    result = []
    if previous:
        result.append({'time': start, **samples[max(previous)]})
    for stamp in sorted(samples):
        if start < stamp <= end:
            result.append({'time': stamp, **samples[stamp]})
    return result

def outdoor_history(rows,start,end):
    """Observed outdoor context at room snapshot timestamps; no interpolation."""
    samples={}
    for stamp,attrs in rows:
        if isfinite(stamp) and start <= stamp <= end:
            samples[stamp]=reading(attrs.get('outdoor_temperature'),-60,60)
    return [{'time':stamp,'outdoor_temperature':samples[stamp]} for stamp in sorted(samples)]
