"""Persistent passive forecast ledger. No transport or scheduler side effects."""
import asyncio
from copy import deepcopy
from .history import reading
from .reliability import MAX_EVIDENCE_AGE

MAX_PAIRED_RECORDS = 20000

def validated_number(value, low, high):
    result = reading(value, low, high)
    if result is None:
        raise ValueError('Invalid prediction measurement')
    return result

def forecast_record(created, current, desired, minutes, candidate_minutes=None):
    created = validated_number(created, 0, 10**12)
    current = validated_number(current, -50, 80)
    desired = validated_number(desired, 5, 25)
    minutes = validated_number(minutes, 0, 1440)
    if desired <= current or minutes <= 0:
        raise ValueError('Forecast requires a positive warming interval')
    result={'created':created,'current':current,'desired':desired,
            'predicted_minutes':minutes,'observed':None,'actual_minutes':None,
            'error_minutes':None}
    if candidate_minutes is not None:
        result['candidate_minutes']=validated_number(candidate_minutes,0.000001,1440)
        result['candidate_error_minutes']=None
    return result

def observed_record(record, observed, temperature):
    observed = validated_number(observed, 0, 10**12)
    temperature = validated_number(temperature, -50, 80)
    if record['observed'] is not None or observed <= record['created'] or temperature < record['desired']:
        return None
    actual = (observed-record['created'])/60
    result={**record,'observed':observed,'actual_minutes':round(actual,1),
            'error_minutes':round(record['predicted_minutes']-actual,1)}
    if 'candidate_minutes' in record:
        result['candidate_error_minutes']=round(record['candidate_minutes']-actual,1)
    return result

def restore_record(record, *, completed):
    if not isinstance(record, dict):
        raise ValueError('Invalid stored prediction')
    base = forecast_record(record.get('created'),record.get('current'),
                           record.get('desired'),record.get('predicted_minutes'),record.get('candidate_minutes'))
    if completed:
        base = observed_record(base,record.get('observed'),base['desired'])
        if base is None:
            raise ValueError('Invalid stored completion')
    if record != base:
        raise ValueError('Inconsistent stored prediction')
    return base

def restore_ledger(data):
    if not isinstance(data, dict) or set(data) not in ({'pending','completed'}, {'pending','completed','paired_completed'}):
        raise ValueError('Invalid stored prediction ledger')
    if not isinstance(data['completed'], list):
        raise ValueError('Invalid stored completion list')
    pending = data['pending']
    if pending is not None:
        pending = restore_record(pending,completed=False)
    completed = [restore_record(row,completed=True) for row in data['completed']]
    paired = data.get('paired_completed', [row for row in completed if 'candidate_minutes' in row])
    if not isinstance(paired, list):
        raise ValueError('Invalid stored paired completion list')
    paired = [restore_record(row,completed=True) for row in paired]
    if any('candidate_minutes' not in row for row in paired):
        raise ValueError('Invalid stored paired prediction')
    return pending, completed[-20:], paired[-MAX_PAIRED_RECORDS:]

class PredictionLedger:
    """One pending forecast, latest twenty baseline observations and separate paired evidence.

    The caller must supply a trustworthy, continuous observation context.
    Unknown or interrupted heating is not evidence of forecast success.
    """
    def __init__(self, store):
        self.store = store
        self.lock = asyncio.Lock()
        self.pending = None
        self.completed = []
        self.paired_completed = []

    async def load(self):
        async with self.lock:
            data = await self.store.async_load()
            if data is None:
                data = {'pending':None,'completed':[]}
            self.pending, self.completed, self.paired_completed = restore_ledger(data)

    async def _commit(self, pending, completed, paired_completed):
        await self.store.async_save({'pending':deepcopy(pending),'completed':deepcopy(completed),'paired_completed':deepcopy(paired_completed)})
        self.pending = pending
        self.completed = completed
        self.paired_completed = paired_completed

    async def record(self, created, current, desired, minutes, *, candidate_minutes=None):
        async with self.lock:
            record = forecast_record(created,current,desired,minutes,candidate_minutes)
            if self.pending is not None:
                return False
            await self._commit(record,self.completed,self.paired_completed)
            return True

    async def observe(self, observed, temperature, *, continuous):
        async with self.lock:
            if self.pending is None:
                return False
            if continuous is not True:
                await self._commit(None,self.completed,self.paired_completed)
                return False
            result = observed_record(self.pending,observed,temperature)
            if result is None:
                return False
            paired = [row for row in self.paired_completed if 0 <= observed-row['observed'] <= MAX_EVIDENCE_AGE]
            if 'candidate_minutes' in result:
                paired.append(result)
            await self._commit(None,(self.completed+[result])[-20:],paired[-MAX_PAIRED_RECORDS:])
            return True
