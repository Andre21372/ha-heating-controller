"""Persistent per-room controller. Transport is injected; disabled by default."""
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from uuid import uuid4
from math import isfinite
import asyncio
from .engine import Block, schedule_target, next_deadline, target, retry_allowed


def temperature(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or not 5 <= value <= 25:
        raise ValueError('Temperature must be between 5 and 25')
    return float(value)


def aware(now):
    if now.utcoffset() is None:
        raise ValueError('Timezone-aware datetime required')
    return now


def validate_blocks(blocks):
    result = []
    keys = set()
    for b in blocks:
        if type(b.weekday) is not int or not 0 <= b.weekday <= 6 or type(b.minute) is not int or not 0 <= b.minute < 1440:
            raise ValueError('Invalid schedule block')
        key = (b.weekday, b.minute)
        if key in keys:
            raise ValueError('Duplicate schedule start')
        keys.add(key)
        result.append(Block(*key, temperature(b.temperature)))
    return sorted(result, key=lambda b: (b.weekday, b.minute))


@dataclass
class RoomState:
    blocks: list = field(default_factory=list)
    mode: str = 'schedule'
    manual: float = 20
    deadline: float | None = None
    duration: str = 'next'
    changed: float = 0
    pending: dict | None = None
    history: list = field(default_factory=list)
    contexts: list = field(default_factory=list)

    @classmethod
    def restore(cls, data):
        if not data:
            return cls()
        obj = cls(**data)
        if not isinstance(obj.contexts, list):
            raise ValueError('Invalid persisted contexts')
        for row in obj.contexts:
            if not isinstance(row, list) or len(row) != 2 or not isinstance(row[0], str) or not row[0] or type(row[1]) not in (int,float) or not isfinite(row[1]):
                raise ValueError('Invalid persisted context')
        obj.blocks = validate_blocks([Block(**b) for b in obj.blocks])
        temperature(obj.manual)
        if obj.mode not in ('off','schedule','manual') or obj.duration not in ('next','today','unlimited','30m','1h','2h','custom'):
            raise ValueError('Invalid persisted mode')
        if obj.deadline is not None and (type(obj.deadline) not in (int,float) or not isfinite(obj.deadline)):
            raise ValueError('Invalid persisted deadline')
        if obj.mode == 'manual' and obj.duration != 'unlimited' and obj.deadline is None:
            obj.mode = 'schedule'
        return obj


class RoomController:
    def __init__(self, store, transport, *, enabled=False, contextual_transport=None):
        self.store, self.transport, self.enabled = store, transport, enabled
        self.contextual_transport = contextual_transport
        self.state = RoomState()
        self.lock = asyncio.Lock()
        self.loaded = False

    async def load(self):
        async with self.lock:
            self.state = RoomState.restore(await self.store.async_load())
            self.loaded = True

    async def commit(self, candidate):
        await self.store.async_save(asdict(candidate))
        self.state = candidate

    def copy(self):
        if not self.loaded:
            raise RuntimeError('Controller not loaded')
        return RoomState.restore(asdict(self.state))

    async def schedule(self, blocks, now):
        async with self.lock:
            s = self.copy(); s.blocks = validate_blocks(blocks); s.changed = aware(now).timestamp()
            await self.commit(s)

    async def manual(self, value, now, duration=None, custom=None):
        async with self.lock:
            s = self.copy(); self._manual(s, value, aware(now), duration, custom); await self.commit(s)

    def _manual(self, s, value, now, duration, custom=None):
        # Repeated temperature edits retain the original absolute expiry.
        if duration is None and s.mode == 'manual' and (s.deadline is None or s.deadline > now.timestamp()):
            pass
        else:
            duration = duration or 'next'
            if duration == 'unlimited': end = None
            elif duration == 'next': end = next_deadline(s.blocks, now)
            elif duration == 'today': end = now.replace(hour=23,minute=59,second=59,microsecond=0)
            elif duration == 'custom':
                if custom is None or aware(custom).date() != now.date() or custom.timestamp() <= now.timestamp():
                    raise ValueError('Choose a future time today')
                end = custom
            elif duration in ('30m','1h','2h'):
                end = datetime.fromtimestamp(now.timestamp()+{'30m':1800,'1h':3600,'2h':7200}[duration], now.tzinfo)
            else: raise ValueError('Unknown duration')
            s.duration = duration; s.deadline = end.timestamp() if end else None
        s.mode = 'manual'; s.manual = temperature(value); s.changed = now.timestamp()

    async def mode(self, mode, now):
        if mode not in ('off','schedule'):
            raise ValueError('Use manual() for manual mode')
        async with self.lock:
            s=self.copy(); s.mode=mode; s.deadline=None; s.changed=aware(now).timestamp(); await self.commit(s)

    async def external(self, value, observed_at, now, *, window=False, away=False, vacation=False, boost=False, context_id=None, parent_id=None):
        async with self.lock:
            s=self.copy(); stamp=aware(observed_at).timestamp(); current=aware(now).timestamp()
            value=temperature(value)
            if not 0 <= current-stamp <= 120 or stamp < s.changed or s.mode=='off' or window is not False or away or vacation or boost:
                return False
            if any(cid in (context_id, parent_id) and 0 <= current-sent_at <= 180 for cid,sent_at in s.contexts):
                return False
            if any(isinstance(h,list) and len(h)==2 and 0<=current-h[1]<=180 and abs(value-h[0])<0.1 for h in s.history):
                return False
            expected=s.manual if s.mode=='manual' and (s.deadline is None or s.deadline>current) else schedule_target(s.blocks,now)
            if abs(value-expected)<0.25:
                return False
            self._manual(s,value,now,None); await self.commit(s); return True

    async def reconcile(self, now, actual, *, window=False, away=False, vacation=False, boost=False):
        async with self.lock:
            s=self.copy(); stamp=aware(now).timestamp()
            if s.mode=='manual' and s.deadline is not None and stamp>=s.deadline:
                s.mode='schedule'; s.deadline=None; await self.commit(s)
            action,value=target(mode=s.mode,window=window,away=away,vacation=vacation,boost=boost,scheduled=schedule_target(s.blocks,now),manual=s.manual)
            if not self.enabled or actual is None or action=='hold':
                return ('preview',action,value)
            if actual.get('mode')==action and (action=='off' or abs((actual.get('target') if isinstance(actual.get('target'),(int,float)) else -999)-value)<0.06):
                if s.pending is not None: s.pending=None; await self.commit(s)
                return ('confirmed',action,value)
            p=s.pending; attempts=0
            if isinstance(p,dict) and p.get('action')==action and p.get('value')==value:
                attempts=p.get('attempts'); previous=p.get('time')
                if type(previous) not in (int,float) or not retry_allowed(attempts,stamp-previous):
                    return ('blocked',action,value)
            s.pending=dict(action=action,value=value,attempts=attempts+1,time=stamp)
            if action=='heat': s.history=([h for h in s.history if 0<=stamp-h[1]<=180]+[[value,stamp]])[-8:]
            context_id = None
            if self.contextual_transport is not None:
                context_id = uuid4().hex
                s.contexts = ([row for row in s.contexts if 0 <= stamp-row[1] <= 180]+[[context_id,stamp]])[-8:]
            # Persist before any side effect. A failed send consumes an attempt.
            await self.commit(s)
            if self.contextual_transport is not None:
                await self.contextual_transport(action,value,context_id)
            else:
                await self.transport(action,value)
            return ('sent',action,value)
