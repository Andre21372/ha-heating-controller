"""Exploratory weather-stratified warming evidence, not control policy."""
from statistics import median
from .analytics import MIN_CYCLES
from .history import reading

def weather_cycles(cycles, outdoor):
    """Attach observed onset temperature only, never future or interpolated data."""
    points = {row['time']: reading(row.get('outdoor_temperature'), -60, 60)
              for row in outdoor}
    result = []
    for cycle in cycles:
        value = points.get(cycle['start'])
        if value is not None:
            result.append({**cycle, 'outdoor_temperature': value})
    return result

def weather_band(value):
    """Five-degree bins; negative temperatures use floor, not truncation."""
    return int(value // 5) * 5

def compare_weather(cycles, outdoor):
    """Compare weather-bin median against baseline on identical past-only holdouts."""
    measured = weather_cycles(cycles, outdoor)
    bands = {}
    earlier = []
    errors = []
    for cycle in sorted(measured, key=lambda row: row['start']):
        band = weather_band(cycle['outdoor_temperature'])
        bands.setdefault(band, []).append(cycle['degrees_per_hour'])
        past = [row for row in earlier if row['end'] <= cycle['start']]
        matching = [row['degrees_per_hour'] for row in past
                    if weather_band(row['outdoor_temperature']) == band]
        if len(matching) >= MIN_CYCLES:
            actual = cycle['duration_seconds'] / 60
            gain = cycle['gain']
            baseline = gain * 60 / median(row['degrees_per_hour'] for row in past)
            candidate = gain * 60 / median(matching)
            errors.append((abs(baseline-actual), abs(candidate-actual)))
        earlier.append(cycle)
    count = len(errors)
    return {
        'total_cycles': len(cycles),
        'measured_cycles': len(measured),
        'bands': [{'minimum': band, 'maximum': band+5, 'count': len(rates),
                   'rate': round(median(rates), 2)} for band, rates in sorted(bands.items())],
        'validation_count': count,
        'baseline_mae': round(sum(a for a,b in errors)/count, 1) if count >= MIN_CYCLES else None,
        'weather_mae': round(sum(b for a,b in errors)/count, 1) if count >= MIN_CYCLES else None,
        'status': 'measured' if count >= MIN_CYCLES else 'insufficient_data',
    }
