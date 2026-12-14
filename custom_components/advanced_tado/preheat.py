"""Read-only preheat recommendation based on the next effective schedule rise."""
from datetime import timedelta
from math import ceil
from .engine import scheduled_instant, schedule_target
from .history import reading

MAX_LEAD_MINUTES = 180
MAX_RATE_AGE = 86400

def next_rise(blocks, now):
    current = schedule_target(blocks,now)
    candidates = {}
    for block in blocks:
        day = now.date()+timedelta(days=(block.weekday-now.weekday())%7)
        instant = scheduled_instant(day,block.minute,now.tzinfo).timestamp()
        if instant <= now.timestamp():
            instant = scheduled_instant(day+timedelta(days=7),block.minute,now.tzinfo).timestamp()
        # Collapsed DST gap: last wall-clock block takes precedence.
        candidates[instant] = max(candidates.get(instant,(-1,0)),(block.minute,block.temperature))
    for instant,(_,desired) in sorted(candidates.items()):
        if desired > current:
            return instant,desired
        current = desired
    return None

def recommendation(blocks, now, current, rate, rate_stamp, quality, *, eligible):
    result = {'status':'ineligible','target_at':None,'target':None,
              'start_at':None,'lead_minutes':None}
    if eligible is not True:
        return result
    upcoming = next_rise(blocks,now)
    if upcoming is None:
        result['status']='no_rise'
        return result
    deadline,desired = upcoming
    result.update(target_at=deadline,target=desired)
    current = reading(current,-50,80)
    if current is None:
        result['status']='insufficient_data'
        return result
    if current >= desired:
        result['status']='already_warm'
        return result
    rate = reading(rate,0.000001,100)
    rate_stamp = reading(rate_stamp,0,10**12)
    margin = reading(quality.get('margin_minutes'),0,1440)
    if (rate is None or rate_stamp is None or not 0 <= now.timestamp()-rate_stamp <= MAX_RATE_AGE
            or quality.get('status')!='measured' or margin is None):
        result['status']='insufficient_data'
        return result
    lead = ceil((desired-current)*60/rate+margin)
    if lead > MAX_LEAD_MINUTES:
        result['status']='lead_exceeds_limit'
        return result
    start = deadline-lead*60
    result.update(status='start_due' if start <= now.timestamp() else 'planned',
                  start_at=start,lead_minutes=lead)
    return result
