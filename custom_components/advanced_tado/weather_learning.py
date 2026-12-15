"""Durable per-room weather evidence; never changes heating or the baseline model."""
from .history import reading
from .weather_analysis import compare_weather, weather_band
from statistics import median
from copy import deepcopy
import asyncio

RETENTION=365*86400
MAX_CYCLES=20000
MIN_VALIDATIONS=20
MIN_IMPROVEMENT=0.10
RECENT_EVIDENCE_AGE=30*86400

def valid_cycle(row):
    if not isinstance(row,dict):
        return None
    start=reading(row.get('start'),0,10**12)
    end=reading(row.get('end'),0,10**12)
    gain=reading(row.get('gain'),0.3,130)
    outdoor=reading(row.get('outdoor_temperature'),-60,60)
    if None in (start,end,gain,outdoor) or end-start<600:
        return None
    return {'start':start,'end':end,'duration_seconds':end-start,'gain':gain,
            'degrees_per_hour':gain*3600/(end-start),'outdoor_temperature':outdoor}

class WeatherLearning:
    def __init__(self,store):
        self.store=store
        self.cycles=[]
        self.lock=asyncio.Lock()
        self._assessment_key=None
        self._assessment=None

    def retained(self,rows,stamp):
        by_key={}
        for row in rows:
            cycle=valid_cycle(row)
            if cycle is not None and 0<=stamp-cycle['end']<=RETENTION:
                by_key[(cycle['start'],cycle['end'])]=cycle
        return sorted(by_key.values(),key=lambda row:row['end'])[-MAX_CYCLES:]

    async def load(self,stamp):
        data=await self.store.async_load()
        if data is None:
            return
        if not isinstance(data,dict) or not isinstance(data.get('cycles'),list):
            raise ValueError('Invalid weather learning archive')
        self.cycles=self.retained(data['cycles'],stamp)
        self._assessment_key=None

    async def prune(self,stamp):
        """Persist expired evidence removal without redundant writes."""
        await self.merge(stamp,[])

    async def record(self,stamp,cycle):
        await self.merge(stamp,[cycle])

    async def merge(self,stamp,rows):
        async with self.lock:
            retained=self.retained(self.cycles+list(rows),stamp)
            if retained!=self.cycles:
                await self.store.async_save({'cycles':retained})
                self.cycles=retained
                self._assessment_key=None

    def shadow_rate(self,stamp,outdoor):
        """Use only completed, recent matching cycles at forecast onset."""
        value=reading(outdoor,-60,60)
        rates=[c['degrees_per_hour'] for c in self.retained(self.cycles,stamp)
               if value is not None and stamp-c['end']<=RECENT_EVIDENCE_AGE
               and weather_band(c['outdoor_temperature'])==weather_band(value)]
        return median(rates) if len(rates)>=3 else None

    def assess(self,stamp,outdoor):
        cycles=self.retained(self.cycles,stamp)
        recent=[c for c in cycles if stamp-c['end']<=RECENT_EVIDENCE_AGE]
        # The archive is replaced on writes; membership changes at exact expiry boundaries.
        key=(tuple((c['start'],c['end']) for c in cycles),tuple((c['start'],c['end']) for c in recent))
        if key!=self._assessment_key:
            self._assessment=(compare_weather(cycles,[{'time':c['start'],'outdoor_temperature':c['outdoor_temperature']} for c in cycles]),
                              compare_weather(recent,[{'time':c['start'],'outdoor_temperature':c['outdoor_temperature']} for c in recent]))
            self._assessment_key=key
        result,recent_validation=deepcopy(self._assessment)
        baseline=result['baseline_mae']
        candidate=result['weather_mae']
        qualified=(result['validation_count']>=MIN_VALIDATIONS and baseline is not None
                   and baseline>0 and candidate is not None
                   and candidate<=baseline*(1-MIN_IMPROVEMENT))
        value=reading(outdoor,-60,60)
        rates=[c['degrees_per_hour'] for c in cycles
               if value is not None and weather_band(c['outdoor_temperature'])==weather_band(value)]
        return {'recent_validation':recent_validation,'validation':result,'qualified':qualified,'matching_cycles':len(rates),
                'candidate_rate':median(rates) if qualified and len(rates)>=3 else None,
                'active_model':'baseline'}
