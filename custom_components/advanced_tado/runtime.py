"""One read-only cloud account, with persisted conservative quota and tokens."""
from time import time
from .tado.auth import Auth, Tokens
from .tado.cloud import Cloud

class CloudRuntime:
    def __init__(self, store, session, clock=time):
        self.store, self.session, self.clock = store, session, clock
        self.data = {}
        self.auth = Auth(self.post, self.save_token, clock)
        self.cloud = Cloud(self.get, self.auth, clock)

    async def load(self):
        self.data = await self.store.async_load() or {}
        if self.data.get('refresh') and not self.data.get('refresh_uncertain'):
            self.auth.tokens = Tokens('', self.data['refresh'], 0)
        self.auth.refresh_uncertain = bool(self.data.get('refresh_uncertain'))
        quota = self.data.get('quota', {})
        if quota.get('reset', 0) > self.clock():
            self.cloud.remaining = max(0, min(self.cloud.budget, int(quota['remaining'])))
            self.cloud.reset = quota['reset']
        self.cloud.blocked_until = quota.get('blocked_until', 0)

    async def save_token(self, refresh):
        self.data.update(refresh=refresh, refresh_uncertain=False)
        await self.store.async_save(self.data)

    async def post(self, url, body):
        if body.get('grant_type') == 'refresh_token':
            self.data['refresh_uncertain'] = True
            await self.store.async_save(self.data)
        async with self.session.post(url, data=body, allow_redirects=False) as response:
            return response.status, await response.json(content_type=None)

    async def save_quota(self):
        self.data['quota'] = dict(remaining=self.cloud.remaining, reset=self.cloud.reset, blocked_until=self.cloud.blocked_until)
        await self.store.async_save(self.data)

    async def get(self, url, token):
        # Save the debit before sending the request: restart cannot restore spent credits.
        await self.save_quota()
        async with self.session.get(url, headers={'Authorization': 'Bearer '+token}, allow_redirects=False) as response:
            return response.status, response.headers, await response.json(content_type=None)

    async def read(self, path, ttl=1800):
        try:
            return await self.cloud.read(path, ttl)
        finally:
            await self.save_quota()
