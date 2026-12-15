"""Passive forecast observation; no actuator or cloud calls."""
import asyncio
from .history import reading
from .analytics import MIN_CYCLES, MIN_DURATION, MIN_GAIN
from statistics import median

MAX_OBSERVATION_GAP = 900
MAX_FORECAST_AGE = 86400
MAX_RATE_AGE = 86400

class ForecastObserver:
    def __init__(self, ledger, store=None):
        self.ledger = ledger
        self.store = store
        self.lock = asyncio.Lock()
        self.previous = None
        self.rate = None
        self.rate_stamp = None
        self.active_cycle = None
        self.learned_cycles = []
        self.weather = None
        self.cycle_outdoor = None

    async def load(self, stamp):
        """Restore completed evidence only; never restore active cycle continuity."""
        async with self.lock:
            data = await self.store.async_load()
            if data is None:
                return
            if not isinstance(data, dict) or set(data) != {'cycles'} or not isinstance(data['cycles'], list):
                raise ValueError('Invalid stored learning evidence')
            restored = []
            for row in data['cycles']:
                if not isinstance(row, (tuple,list)) or len(row) != 2:
                    raise ValueError('Invalid stored learning cycle')
                end = reading(row[0],0,10**12)
                rate = reading(row[1],0.000001,100)
                if end is None or rate is None:
                    raise ValueError('Invalid stored learning measurement')
                if 0 <= stamp-end <= MAX_RATE_AGE:
                    restored.append((end,rate))
            self.learned_cycles = sorted(restored)[-20:]
            self.refresh_rate(stamp)

    def refresh_rate(self, stamp):
        self.learned_cycles = [(end,value) for end,value in self.learned_cycles
                               if 0 <= stamp-end <= MAX_RATE_AGE]
        if len(self.learned_cycles) >= MIN_CYCLES:
            self.learn(median(value for end,value in self.learned_cycles),
                       max(end for end,value in self.learned_cycles))
        else:
            self.rate = self.rate_stamp = None

    def learn(self, rate, stamp):
        self.rate = reading(rate, 0.000001, 100)
        self.rate_stamp = stamp

    async def learn_observation(self, stamp, current, desired, heating, continuous, previous, outdoor=None):
        """Learn only from completed local HVAC-action cycles, before future forecasts."""
        if not continuous:
            self.active_cycle = None
        elif heating is True and previous[2] is False:
            self.active_cycle = (stamp,current)
            self.cycle_outdoor = outdoor
        elif heating is False and self.active_cycle is not None:
            start, initial = self.active_cycle
            self.active_cycle = None
            elapsed = stamp-start
            gain = current-initial
            if elapsed >= MIN_DURATION and gain >= MIN_GAIN:
                rate = gain*3600/elapsed
                recent = [(end,value) for end,value in self.learned_cycles
                          if 0 <= stamp-end <= MAX_RATE_AGE]
                recent = (recent+[(stamp,rate)])[-20:]
                if self.store is not None:
                    await self.store.async_save({'cycles':recent})
                self.learned_cycles = recent
                self.refresh_rate(stamp)
                if self.weather is not None and self.cycle_outdoor is not None:
                    await self.weather.record(stamp,{'start':start,'end':stamp,'gain':gain,'outdoor_temperature':self.cycle_outdoor})

    async def update(self, stamp, actual, *, eligible, heating):
        """Start only on observed heating onset; reject broken continuity.

        The timestamp must describe a fresh source observation, not a timer
        replay of a cached reading. Reload deliberately loses continuity.
        """
        async with self.lock:
            current = reading(actual.get('temperature'), -50, 80)
            desired = reading(actual.get('target'), 5, 25)
            valid = eligible is True and current is not None and desired is not None and type(heating) is bool
            previous = self.previous
            if previous is not None and stamp <= previous[0]:
                return
            self.previous = (stamp,desired,heating) if valid else None
            continuous = (valid and previous is not None
                          and stamp-previous[0] <= MAX_OBSERVATION_GAP
                          and previous[1] == desired)
            await self.learn_observation(stamp,current,desired,heating,continuous,previous,actual.get('outdoor_temperature'))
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
            if self.learned_cycles:
                self.refresh_rate(stamp)
            if self.rate is None or not 0 <= stamp-self.rate_stamp <= MAX_RATE_AGE:
                return
            minutes = (desired-current)*60/self.rate
            if minutes <= 1440:
                rate=self.weather.shadow_rate(stamp,actual.get('outdoor_temperature')) if self.weather is not None else None
                candidate=(desired-current)*60/rate if rate is not None else None
                if candidate is not None and candidate<=1440:
                    await self.ledger.record(stamp,current,desired,minutes,candidate_minutes=candidate)
                else:
                    await self.ledger.record(stamp,current,desired,minutes)
