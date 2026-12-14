"""Pure, deterministic heating decisions; no Home Assistant dependencies."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import isfinite

@dataclass(frozen=True)
class Block:
    weekday: int
    minute: int
    temperature: float


def number(value, fallback):
    try:
        value = float(value)
        return value if isfinite(value) else fallback
    except (TypeError, ValueError):
        return fallback


def scheduled_instant(day, minute, tz):
    """First occurrence of an ambiguous time; gaps start at first valid minute."""
    wall = datetime.combine(day, datetime.min.time()).replace(tzinfo=tz)
    wall += timedelta(minutes=minute)
    # A nonexistent wall time does not survive a UTC round trip.
    # Advance to the first real local minute, without shifting later blocks.
    while True:
        candidate = wall.replace(fold=0)
        roundtrip = candidate.astimezone(timezone.utc).astimezone(tz)
        if roundtrip.replace(tzinfo=None) == wall.replace(tzinfo=None):
            return candidate
        wall += timedelta(minutes=1)


def schedule_target(blocks, now, fallback=15):
    if not blocks:
        return fallback
    # Compare absolute instants: the clock going backward must not undo a block.
    today = now.date()
    current = now.timestamp()
    candidates = []
    for b in blocks:
        day = today - timedelta(days=(now.weekday()-b.weekday)%7)
        instant = scheduled_instant(day,b.minute,now.tzinfo).timestamp()
        if instant > current:
            day -= timedelta(days=7)
            instant = scheduled_instant(day,b.minute,now.tzinfo).timestamp()
        candidates.append((instant,b.minute,b.temperature))
    # If multiple skipped starts collapse to one instant, the latest wall block wins.
    return max(candidates)[2]


def next_deadline(blocks, now):
    end = now.replace(hour=23, minute=59, second=59, microsecond=0)
    candidates = [scheduled_instant(now.date(),b.minute,now.tzinfo) for b in blocks if b.weekday == now.weekday()]
    return min([end]+[x for x in candidates if x.timestamp() > now.timestamp()],key=lambda x:x.timestamp())


def target(*, mode='schedule', window=False, vacation=False, away=False, boost=False,
           scheduled=15, manual=20, vacation_temp=12, away_temp=10, boost_temp=21,
           deadline=None, now=None, fallback=15, minimum=5, maximum=25):
    if mode == 'off' or window is True:
        return ('off', None)
    if window is None or mode not in ('schedule','manual'):
        return ('hold', None)
    if vacation: value = vacation_temp
    elif away: value = away_temp
    elif boost: value = boost_temp
    elif mode == 'manual' and (deadline is None or (now is not None and now < deadline)): value = manual
    else: value = scheduled
    return ('heat', min(maximum, max(minimum, number(value, fallback))))


def retry_allowed(attempts, elapsed, base=30):
    if type(attempts) is not int or not 0 <= attempts < 4 or not isfinite(elapsed) or elapsed < 0:
        return False
    return attempts == 0 or elapsed >= base * 2**(attempts-1)
