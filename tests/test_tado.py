import sys, pathlib, unittest
from types import SimpleNamespace as NS
sys.path.insert(0,str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado'))
from tado.auth import Auth, Tokens, AuthError
from tado.cloud import Cloud, CloudUnavailable
from tado.local import discover, snapshot
class TestTado(unittest.IsolatedAsyncioTestCase):
    async def test_auth(self):
        now=[0]; calls=[]; saved=[]
        async def post(url,body):
            calls.append(body)
            if url.endswith('device_authorize'): return 200,dict(device_code='secret',user_code='ABC',verification_uri='https://login.tado.com/oauth2/device',expires_in=300,interval=5)
            if len(calls)==2: return 400,{'error':'slow_down'}
            return 200,dict(access_token='access',refresh_token='refresh',expires_in=3600)
        async def persist(x): saved.append(x)
        a=Auth(post,persist,lambda:now[0]); self.assertNotIn('device_code',await a.begin());self.assertIsNone(await a.poll());self.assertEqual(len(calls),1)
        now[0]=5;self.assertIsNone(await a.poll());now[0]=10;self.assertIsNone(await a.poll());self.assertEqual(len(calls),2)
        now[0]=15;self.assertEqual(await a.poll(),'access');self.assertEqual(saved,['refresh']);self.assertEqual(await a.access(),'access')
    async def test_refresh_failure(self):
        async def post(*args): return 400,{}
        async def save(x): pass
        a=Auth(post,save,lambda:100);a.tokens=Tokens('old','refresh',50)
        with self.assertRaises(AuthError): await a.access()
        with self.assertRaises(AuthError): await a.access()
    async def test_quota_cache(self):
        class A:
            async def access(self): return 'token'
        calls=[]
        async def get(url,token):
            calls.append(url);return 200,{'RateLimit':'"perday";r=10'}, {'zones':[]}
        c=Cloud(get,A(),lambda:0);self.assertEqual(await c.read('/me'),{'zones':[]});await c.read('/me');self.assertEqual(len(calls),1)
        with self.assertRaises(CloudUnavailable): await c.read('/homes/1/zones')
        with self.assertRaises(ValueError): await c.read('/homes/1/zones/2/overlay')
    async def test_429(self):
        class A:
            async def access(self): return 'token'
        async def get(*args): return 429,{'ratelimit':'"perday";r=0;t=123'},{}
        c=Cloud(get,A(),lambda:0)
        with self.assertRaises(CloudUnavailable): await c.read('/me')
        self.assertEqual(c.reset,123)
        with self.assertRaises(CloudUnavailable): await c.read('/me')
        self.assertEqual(c.calls,1)
    def test_discovery(self):
        def e(platform='homekit_controller',device='t',disabled=None,domain='climate'):
            return NS(domain=domain,platform=platform,device_id=device,disabled_by=disabled,entity_id=domain+'.'+platform+str(device))
        devices={'t':NS(manufacturer='tado°'),'x':NS(manufacturer='Other'),'unknown':NS(manufacturer=None)}
        looked_up=[]
        def get_device(device_id):
            looked_up.append(device_id)
            return devices.get(device_id)
        entries=[e(),e(),e('tado_ce'),e(device='x'),e(disabled='user'),
                 e(device=None),e(device='missing'),e(device='unknown'),e(domain='sensor')]
        self.assertEqual(discover(entries,get_device),['climate.homekit_controllert'])
        self.assertEqual(looked_up,['t','t','x','missing','unknown'])
    def test_snapshot(self):
        self.assertIsNone(snapshot(NS(state='unavailable')))
        self.assertEqual(snapshot(NS(state='heat',attributes={'temperature':20}))['target'],20)

    async def test_reserve_respects_server_reset_with_nonzero_remaining(self):
        now=[0]; calls=[]
        class A:
            async def access(self): return 'token'
        async def get(*args):
            calls.append(args); return 200,{'RateLimit':'"perday";r=10;t=120'},{}
        c=Cloud(get,A(),lambda:now[0])
        await c.read('/me',ttl=0)
        self.assertEqual(c.reset,120)
        now[0]=119
        with self.assertRaises(CloudUnavailable): await c.read('/me',ttl=0)
        self.assertEqual(len(calls),1)
        now[0]=120
        await c.read('/me',ttl=0)
        self.assertEqual(len(calls),2)
