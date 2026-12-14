"""Read-only quota-aware cloud access, with per-client serialized caching."""
import asyncio
import re
from time import monotonic
from copy import deepcopy

class CloudUnavailable(Exception):

    """Domain-specific operational failure."""

class Cloud:
    def __init__(self, get, auth, clock=monotonic, budget=100, reserve=10):
        self.get, self.auth, self.clock = get, auth, clock
        self.budget, self.reserve = budget, reserve
        self.remaining = budget
        self.reset = clock()+86400
        self.cache = {}
        self.lock = asyncio.Lock()
        self.calls = 0
        self.blocked_until = 0

    def _quota(self, headers):
        header = next((v for k,v in headers.items() if k.lower()=='ratelimit'), '')
        if 'perday' not in header: return
        r = re.search(r'(?:^|;)\s*r=(\d+)',header)
        t = re.search(r'(?:^|;)\s*t=(\d+)',header)
        if r: self.remaining = min(self.remaining, int(r[1]))
        if t and r: self.reset = self.clock()+max(1,int(t[1]))

    async def read(self, path, ttl=1800):
        if not re.fullmatch(r'/me|/homes/\d+/(?:zones|zoneStates|devices|state)',path):
            raise ValueError('unsupported read path')
        async with self.lock:
            now=self.clock()
            if path in self.cache and now-self.cache[path][0]<ttl:
                return deepcopy(self.cache[path][1])
            if now>=self.reset: self.remaining,self.reset=self.budget,now+86400
            if self.remaining<=self.reserve or now<self.blocked_until:
                raise CloudUnavailable('quota or cooldown')
            token=await self.auth.access()
            self.remaining-=1
            self.calls+=1
            try:
                status,headers,data=await self.get('https://my.tado.com/api/v2'+path,token)
            except Exception:
                self.blocked_until=self.clock()+60
                raise CloudUnavailable('transport unavailable') from None
            self._quota(headers)
            if status==429:
                self.remaining=0
                raise CloudUnavailable('rate limited')
            if status!=200:
                self.blocked_until=self.clock()+60
                raise CloudUnavailable('cloud unavailable')
            self.cache[path]=(self.clock(),deepcopy(data))
            return deepcopy(data)
