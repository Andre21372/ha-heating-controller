"""Additional independent regression scenarios; no real HA or Tado calls."""
import asyncio
import copy
import pathlib
import sys
import types
import unittest
from datetime import datetime, timezone, timedelta
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.tado.cloud import Cloud, CloudUnavailable
from advanced_tado.tado.auth import Auth, AuthError, Tokens
from advanced_tado.migration import convert_schedule, DAYS
from advanced_tado.controller import RoomController, RoomState, Block

class AuthStub:
    async def access(self): return 'fake-token'

class CloudRegression(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.now=0; self.requests=[]; self.status=200; self.headers={}
        async def get(url,token):
            self.requests.append(url)
            if self.status is None: raise OSError('offline')
            return self.status,self.headers,{'zones':[1]}
        self.c=Cloud(get,AuthStub(),lambda:self.now)
    async def test_parallel_reads_coalesced(self):
        result=await asyncio.gather(*[self.c.read('/me') for _ in range(20)])
        self.assertEqual(len(self.requests),1)
        self.assertTrue(all(x=={'zones':[1]} for x in result))
    async def test_cache_isolation(self):
        data=await self.c.read('/me'); data['zones'].append(2)
        self.assertEqual(await self.c.read('/me'),{'zones':[1]})
    async def test_cache_expiry_boundary(self):
        await self.c.read('/me',ttl=60); self.now=59
        await self.c.read('/me',ttl=60); self.assertEqual(len(self.requests),1)
        self.now=60; await self.c.read('/me',ttl=60); self.assertEqual(len(self.requests),2)
    async def test_quota_reserve(self):
        self.c.remaining=10
        with self.assertRaises(CloudUnavailable): await self.c.read('/me')
        self.assertEqual(self.requests,[])
    async def test_cached_data_at_quota_limit(self):
        await self.c.read('/me'); self.c.remaining=0
        self.assertEqual(await self.c.read('/me'),{'zones':[1]})
        self.assertEqual(len(self.requests),1)
    async def test_daily_reset(self):
        self.c.remaining=0; self.now=86400
        await self.c.read('/me'); self.assertEqual(self.c.remaining,99)
    async def test_header_cannot_increase_quota(self):
        self.c.remaining=20; self.headers={'RateLimit':'"perday";r=90'}
        await self.c.read('/me'); self.assertEqual(self.c.remaining,19)
    async def test_network_failure_cooldown(self):
        self.status=None
        with self.assertRaises(CloudUnavailable): await self.c.read('/me')
        self.now=59
        with self.assertRaises(CloudUnavailable): await self.c.read('/me')
        self.assertEqual(len(self.requests),1)
        self.now=60; self.status=200; await self.c.read('/me')
        self.assertEqual(len(self.requests),2)
    async def test_http_failure_debits_quota(self):
        self.status=503
        with self.assertRaises(CloudUnavailable): await self.c.read('/me')
        self.assertEqual(self.c.remaining,99)
    async def test_mutation_paths_rejected(self):
        for path in ['/homes/1/zones/2/overlay','/me?x=1','https://other.invalid/me','/homes/1/../state']:
            with self.subTest(path=path):
                with self.assertRaises(ValueError): await self.c.read(path)
        self.assertEqual(self.requests,[])

class MigrationRegression(unittest.TestCase):
    def setUp(self):
        self.schedule={d:[{'from':'00:00','to':'07:00','data':{'temperature':19}},{'from':'07:00','to':'24:00','data':{'temperature':19}}] for d in DAYS}
    def test_equal_temperatures_keep_boundaries(self):
        self.assertEqual(len(convert_schedule(self.schedule)),14)
    def test_source_unchanged(self):
        before=copy.deepcopy(self.schedule); convert_schedule(self.schedule); self.assertEqual(before,self.schedule)
    def test_unsorted_blocks(self):
        self.schedule['monday'].reverse()
        self.assertEqual([b.minute for b in convert_schedule(self.schedule) if b.weekday==0],[0,420])
    def test_missing_day(self):
        del self.schedule['sunday']
        with self.assertRaises(ValueError): convert_schedule(self.schedule)
    def test_gap(self):
        self.schedule['monday'][1]['from']='07:01'
        with self.assertRaises(ValueError): convert_schedule(self.schedule)
    def test_overlap(self):
        self.schedule['monday'][1]['from']='06:59'
        with self.assertRaises(ValueError): convert_schedule(self.schedule)
    def test_missing_temperature(self):
        self.schedule['monday'][0]['data']={}
        with self.assertRaises(ValueError): convert_schedule(self.schedule)
    def test_invalid_seconds(self):
        self.schedule['monday'][1]['from']='07:00:01'
        with self.assertRaises(ValueError): convert_schedule(self.schedule)
    def test_invalid_temperature(self):
        for v in [True,None,float('nan'),26,4]:
            with self.subTest(value=v):
                self.schedule['monday'][0]['data']['temperature']=v
                with self.assertRaises(ValueError): convert_schedule(self.schedule)

class PersistenceRegression(unittest.IsolatedAsyncioTestCase):
    async def test_failed_transport_consumes_attempt(self):
        class Store:
            data=None
            async def async_load(self): return copy.deepcopy(self.data)
            async def async_save(self,data): self.data=copy.deepcopy(data)
        calls=[]
        async def send(a,v): calls.append((a,v)); raise OSError('offline')
        c=RoomController(Store(),send,enabled=True); await c.load()
        n=datetime(2026,12,14,7,tzinfo=timezone.utc)
        with self.assertRaises(OSError): await c.reconcile(n,{'mode':'heat','target':10})
        await c.load()
        self.assertEqual((await c.reconcile(n+timedelta(seconds=29),{'mode':'heat','target':10}))[0],'blocked')
        self.assertEqual(len(calls),1)
    def test_missing_finite_deadline_restores_schedule(self):
        self.assertEqual(RoomState.restore({'mode':'manual','duration':'1h','deadline':None}).mode,'schedule')
    def test_nonfinite_deadline_rejected(self):
        with self.assertRaises(ValueError): RoomState.restore({'deadline':float('nan')})
    def test_invalid_mode_rejected(self):
        with self.assertRaises(ValueError): RoomState.restore({'mode':'invalid'})
