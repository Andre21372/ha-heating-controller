"""Passive forecast observation; no actuator or cloud calls."""
import asyncio
from .history import reading

MAX_OBSERVATION_GAP = 900
MAX_FORECAST_AGE = 86400
MAX_RATE_AGE = 86400

class ForecastObserver:
    def __init__(self, ledger):
        self.ledger = ledger
        self.lock = asyncio.Lock()
        self.previous = None
        self.rate = None
        self.rate_stamp = None

    def learn(self, rate, stamp):
        self.rate = reading(rate, 0.000001, 100)
        self.rate_stamp = stamp

    async def update(self, stamp, actual, *, eligible, heating):
        """Start only on observed heating onset; reject broken continuity.

        The timestamp must describe a fresh source observation, not a timer
        replay of a cached reading. Reload deliberately loses continuity.
        """
        async with self.lock:
            current = reading(actual.get('temperature'), -50, 80)
            desired = reading(actual.get('target'), 5, 25)
            valid = eligible is True and current is not None and desired is not None
            previous = self.previous
            if previous is not None and stamp <= previous[0]:
                return
            self.previous = (stamp,desired,heating) if valid else None
            continuous = (valid and previous is not None
                          and stamp-previous[0] <= MAX_OBSERVATION_GAP
                          and previous[1] == desired)
            pending = self.ledger.pending
            if pending is not None:
                if not continuous or desired != pending['desired'] or stamp-pending['created'] > MAX_FORECAST_AGE:
                    await self.ledger.observe(stamp,0,continuous=False)
                elif current >= desired:
                    await self.ledger.observe(stamp,current,continuous=True)
                elif heating is not True:
                    await self.ledger.observe(stamp,0,continuous=False)
                return
            if not continuous or previous[2] is not False or heating is not True or current >= desired:
                return
            if self.rate is None or not 0 <= stamp-self.rate_stamp <= MAX_RATE_AGE:
                return
            minutes = (desired-current)*60/self.rate
            if minutes <= 1440:
                await self.ledger.record(stamp,current,desired,minutes)
