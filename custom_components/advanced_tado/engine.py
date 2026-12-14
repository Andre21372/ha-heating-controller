"""Pure, deterministic heating decisions; no Home Assistant dependencies."""
from dataclasses import dataclass
from datetime import datetime, timedelta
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


def schedule_target(blocks, now, fallback=15):
    current = now.weekday()*1440 + now.hour*60 + now.minute
    ordered = sorted(blocks, key=lambda b: b.weekday*1440+b.minute)
    if not ordered:
        return fallback
    return next((b.temperature for b in reversed(ordered) if b.weekday*1440+b.minute <= current), ordered[-1].temperature)


def next_deadline(blocks, now):
    end = now.replace(hour=23, minute=59, second=59, microsecond=0)
    candidates = [now.replace(hour=b.minute//60, minute=b.minute%60, second=0, microsecond=0) for b in blocks if b.weekday == now.weekday()]
    return min([end]+[x for x in candidates if x > now])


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
