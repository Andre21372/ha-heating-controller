"""Independent OAuth device flow. Transport and token persistence are injected."""
import asyncio
from dataclasses import dataclass, field
from time import monotonic

CLIENT_ID = '1bb50063-6b0c-4d11-bd99-387f4a91cc46'
BASE = 'https://login.tado.com/oauth2/'

class AuthError(Exception):

    """Domain-specific operational failure."""

@dataclass
class Tokens:
    access: str = field(repr=False)
    refresh: str = field(repr=False)
    expires: float

class Auth:
    def __init__(self, post, persist, clock=monotonic):
        self.post, self.persist, self.clock = post, persist, clock
        self.lock = asyncio.Lock()
        self.tokens = None
        self.device = None
        self.next_poll = 0
        self.interval = 5
        self.expiry = 0
        self.refresh_uncertain = False

    async def begin(self):
        async with self.lock:
            status, data = await self.post(BASE+'device_authorize', {'client_id':CLIENT_ID,'scope':'offline_access'})
            if status != 200:
                raise AuthError('device authorization failed')
            self.device = data['device_code']
            self.interval = max(5, int(data.get('interval',5)))
            self.next_poll = self.clock()+self.interval
            self.expiry = self.clock()+int(data['expires_in'])
            return {'user_code': data['user_code'], 'verification_uri': data['verification_uri'], 'expires_in':data['expires_in']}

    async def _accept(self, data):
        token = Tokens(data['access_token'], data['refresh_token'], self.clock()+int(data['expires_in']))
        self.refresh_uncertain = True
        await self.persist(token.refresh)
        self.tokens = token
        self.refresh_uncertain = False
        return token.access

    async def poll(self):
        async with self.lock:
            if not self.device or self.clock() >= self.expiry:
                raise AuthError('authorization expired')
            if self.clock() < self.next_poll:
                return None
            self.next_poll = self.clock()+self.interval
            status, data = await self.post(BASE+'token', {'client_id':CLIENT_ID,'device_code':self.device,'grant_type':'urn:ietf:params:oauth:grant-type:device_code'})
            if status == 200:
                self.device = None
                return await self._accept(data)
            if data.get('error') == 'slow_down':
                self.interval += 5
                self.next_poll = self.clock()+self.interval
            elif data.get('error') != 'authorization_pending':
                self.device = None
                raise AuthError('authorization failed')
            return None

    async def access(self):
        async with self.lock:
            if self.refresh_uncertain:
                raise AuthError('refresh uncertain; reauthorization required')
            if not self.tokens:
                raise AuthError('authorization required')
            if self.tokens.expires > self.clock()+60:
                return self.tokens.access
            self.refresh_uncertain = True
            status, data = await self.post(BASE+'token', {'client_id':CLIENT_ID,'grant_type':'refresh_token','refresh_token':self.tokens.refresh})
            if status != 200:
                raise AuthError('refresh failed; reauthorization required')
            return await self._accept(data)
