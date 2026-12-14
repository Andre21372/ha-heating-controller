"""Persistent passive forecast ledger. No transport or scheduler side effects."""
import asyncio
from copy import deepcopy
from .history import reading

def validated_number(value, low, high):
    result = reading(value, low, high)
    if result is None:
        raise ValueError('Invalid prediction measurement')
    return result

def forecast_record(created, current, desired, minutes):
    created = validated_number(created, 0, 10**12)
    current = validated_number(current, -50, 80)
    desired = validated_number(desired, 5, 25)
    minutes = validated_number(minutes, 0, 1440)
    if desired <= current or minutes <= 0:
        raise ValueError('Forecast requires a positive warming interval')
    return {'created':created,'current':current,'desired':desired,
            'predicted_minutes':minutes,'observed':None,'actual_minutes':None,
            'error_minutes':None}

def observed_record(record, observed, temperature):
    observed = validated_number(observed, 0, 10**12)
    temperature = validated_number(temperature, -50, 80)
    if record['observed'] is not None or observed <= record['created'] or temperature < record['desired']:
        return None
    actual = (observed-record['created'])/60
    return {**record,'observed':observed,'actual_minutes':round(actual,1),
            'error_minutes':round(record['predicted_minutes']-actual,1)}

def restore_record(record, *, completed):
    if not isinstance(record, dict):
        raise ValueError('Invalid stored prediction')
    base = forecast_record(record.get('created'),record.get('current'),
                           record.get('desired'),record.get('predicted_minutes'))
    if completed:
        base = observed_record(base,record.get('observed'),base['desired'])
        if base is None:
            raise ValueError('Invalid stored completion')
    if record != base:
        raise ValueError('Inconsistent stored prediction')
    return base

def restore_ledger(data):
    if not isinstance(data, dict) or set(data) != {'pending','completed'}:
        raise ValueError('Invalid stored prediction ledger')
    if not isinstance(data['completed'], list):
        raise ValueError('Invalid stored completion list')
    pending = data['pending']
    if pending is not None:
        pending = restore_record(pending,completed=False)
    completed = [restore_record(row,completed=True) for row in data['completed']]
    return pending, completed[-20:]

class PredictionLedger:
    """One pending forecast, latest twenty completed observations per room.

    The caller must supply a trustworthy, continuous observation context.
    Unknown or interrupted heating is not evidence of forecast success.
    """
    def __init__(self, store):
        self.store = store
        self.lock = asyncio.Lock()
        self.pending = None
        self.completed = []

    async def load(self):
        async with self.lock:
            data = await self.store.async_load()
            if data is None:
                data = {'pending':None,'completed':[]}
            self.pending, self.completed = restore_ledger(data)

    async def _commit(self, pending, completed):
        await self.store.async_save({'pending':deepcopy(pending),'completed':deepcopy(completed)})
        self.pending = pending
        self.completed = completed

    async def record(self, created, current, desired, minutes):
        async with self.lock:
            record = forecast_record(created,current,desired,minutes)
            if self.pending is not None:
                return False
            await self._commit(record,self.completed)
            return True

    async def observe(self, observed, temperature, *, continuous):
        async with self.lock:
            if self.pending is None:
                return False
            if continuous is not True:
                await self._commit(None,self.completed)
                return False
            result = observed_record(self.pending,observed,temperature)
            if result is None:
                return False
            await self._commit(None,(self.completed+[result])[-20:])
            return True
