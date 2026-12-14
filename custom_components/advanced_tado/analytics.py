"""Passive heating-cycle analysis using observed samples, never device commands."""
from statistics import median
from .history import reading

MAX_GAP = 900
MIN_DURATION = 600
MIN_GAIN = 0.3
MIN_CYCLES = 3

def sample(row):
    stamp = reading(row.get('time'), 0, 10**12)
    indoor = reading(row.get('current_temperature'), -50, 80)
    target = reading(row.get('target_temperature'), 5, 25)
    power = reading(row.get('heat_percentage'), 0, 100)
    if None in (stamp, indoor, target, power):
        return None
    return stamp, indoor, target, power

def heating_cycles(rows):
    """Only complete, continuously observed cycles ending at zero heat demand.

    A cycle already in progress at the left boundary or still active at the
    right boundary is not a completed observation. Gaps and target changes
    invalidate the cycle. The zero-power sample marks its observed end.
    """
    cycles = []
    previous = None
    active = None
    for row in rows:
        point = sample(row)
        if point is None:
            previous = active = None
            continue
        stamp, indoor, target, power = point
        if previous is None or not 0 < stamp-previous[0] <= MAX_GAP:
            active = None
        elif target != previous[2]:
            active = None
        elif power > 0 and previous[3] == 0:
            active = point
        elif power == 0 and active is not None:
            elapsed = stamp-active[0]
            gain = indoor-active[1]
            if elapsed >= MIN_DURATION and gain >= MIN_GAIN:
                cycles.append({'start':active[0], 'end':stamp,
                               'duration_seconds':elapsed, 'gain':gain,
                               'degrees_per_hour':gain*3600/elapsed})
            active = None
        previous = point
    return cycles

def summarize(cycles, current, desired):
    """Median observed warming rate; estimates are not control instructions."""
    count = len(cycles)
    result = {'cycle_count':count, 'rate':None, 'estimated_minutes':None,
              'status':'insufficient_data'}
    if count < MIN_CYCLES:
        return result
    rate = median(c['degrees_per_hour'] for c in cycles)
    result['rate'] = rate
    current = reading(current,-50,80)
    desired = reading(desired,5,25)
    if current is None or desired is None or rate <= 0:
        result['status'] = 'invalid_input'
        return result
    result['estimated_minutes'] = round(max(0,desired-current)*60/rate,1)
    result['status'] = 'estimated'
    return result
