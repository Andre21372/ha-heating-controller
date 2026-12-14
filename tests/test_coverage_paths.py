"""Additional isolated paths identified by the first coverage report."""
import copy
import pathlib
import sys
import types
import unittest
from datetime import datetime, timezone, timedelta
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.mapping import homes, zones, zone_snapshot
from advanced_tado.migration import DAYS, convert_schedule
from advanced_tado.controller import RoomController, Block
from advanced_tado.tado.auth import Auth, AuthError, Tokens
from advanced_tado.tado.local import LocalTransport

class Store:
    def __init__(self): self.data=None
    async def async_load(self): return copy.deepcopy(self.data)
    async def async_save(self,data): self.data=copy.deepcopy(data)

class MappingPaths(unittest.TestCase):
    def test_invalid_zones(self):
        for value in (None, {}, 'bad'):
            with self.subTest(value=value):
                with self.assertRaises(ValueError): zones(value)
    def test_invalid_homes(self):
        for value in (None, [], {}, {'homes':{}}):
            with self.subTest(value=value):
                with self.assertRaises(ValueError): homes(value)
    def test_missing_zone(self):
        self.assertIsNone(zone_snapshot({'zoneStates':{}},'1'))
    def test_non_mapping_snapshot(self):
        self.assertIsNone(zone_snapshot(None,'1'))
    def test_invalid_power(self):
        for value in (True,-1,101,float('nan'),'10'):
            with self.subTest(value=value):
                self.assertIsNone(zone_snapshot({'zoneStates':{'1':{'activityDataPoints':{'heatingPower':{'percentage':value}}}}},'1')['heat_percentage'])
    def test_incomplete_day(self):
        data={d:[{'from':'00:00','to':'24:00','data':{'temperature':19}}] for d in DAYS}
        data['monday'][0]['to']='23:59'
        with self.assertRaises(ValueError): convert_schedule(data)

class ControllerPaths(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.calls=[]
        async def send(a,v): self.calls.append((a,v))
        self.c=RoomController(Store(),send,enabled=True)
        self.now=datetime(2026,12,14,7,tzinfo=timezone.utc)
        await self.c.load()
    async def test_naive_datetime(self):
        with self.assertRaises(ValueError): await self.c.schedule([],self.now.replace(tzinfo=None))
    async def test_unknown_duration(self):
        with self.assertRaises(ValueError): await self.c.manual(20,self.now,'invalid')
    async def test_invalid_mode(self):
        with self.assertRaises(ValueError): await self.c.mode('manual',self.now)
    async def test_not_loaded(self):
        c=RoomController(Store(),self.c.transport)
        with self.assertRaises(RuntimeError): await c.schedule([],self.now)
    async def test_invalid_pending_timestamp(self):
        self.c.state.pending={'action':'heat','value':15,'attempts':1,'time':'bad'}
        self.assertEqual((await self.c.reconcile(self.now,{'mode':'heat','target':10}))[0],'blocked')
        self.assertEqual(self.calls,[])
    async def test_off_confirmation(self):
        await self.c.mode('off',self.now)
        self.assertEqual(await self.c.reconcile(self.now,{'mode':'off'}),('confirmed','off',None))
        self.assertEqual(self.calls,[])

class AuthPaths(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.now=0; self.response=(200,{'device_code':'fake','user_code':'ABC','verification_uri':'https://example.invalid','expires_in':30})
        self.calls=[]; self.saved=[]
        async def post(url,data):
            self.calls.append(data); return self.response
        async def persist(token): self.saved.append(token)
        self.a=Auth(post,persist,lambda:self.now)
    async def test_begin_failure(self):
        self.response=(503,{})
        with self.assertRaises(AuthError): await self.a.begin()
    async def test_poll_expired(self):
        await self.a.begin(); self.now=30
        with self.assertRaises(AuthError): await self.a.poll()
        self.assertEqual(len(self.calls),1)
    async def test_denial_clears_device(self):
        await self.a.begin(); self.now=5; self.response=(400,{'error':'access_denied'})
        with self.assertRaises(AuthError): await self.a.poll()
        self.assertIsNone(self.a.device)
    async def test_no_tokens(self):
        with self.assertRaises(AuthError): await self.a.access()
    async def test_refresh_success(self):
        self.a.tokens=Tokens('old','old-refresh',0)
        self.response=(200,{'access_token':'new','refresh_token':'new-refresh','expires_in':3600})
        self.assertEqual(await self.a.access(),'new')
        self.assertEqual(self.saved,['new-refresh'])
        self.assertFalse(self.a.refresh_uncertain)
    async def test_pending_authorization(self):
        await self.a.begin(); self.now=5; self.response=(400,{'error':'authorization_pending'})
        self.assertIsNone(await self.a.poll()); self.assertIsNotNone(self.a.device)

class LocalPaths(unittest.IsolatedAsyncioTestCase):
    async def test_unavailable(self):
        hass=types.SimpleNamespace(states=types.SimpleNamespace(get=lambda _:None))
        t=LocalTransport(hass,'climate.test',lambda:['climate.test'],enabled=True)
        with self.assertRaises(RuntimeError): await t('heat',20)
    async def test_unsupported_action(self):
        hass=types.SimpleNamespace(states=types.SimpleNamespace(get=lambda _:types.SimpleNamespace(state='heat',attributes={})))
        t=LocalTransport(hass,'climate.test',lambda:['climate.test'],enabled=True)
        with self.assertRaises(ValueError): await t('invalid',20)

class MigrationMalformedRows(unittest.TestCase):
    def test_invalid_block_structure(self):
        for row in (None, {}, {"from":"00:00","to":"24:00","data":None}):
            with self.subTest(row=row):
                data={day:[{"from":"00:00","to":"24:00","data":{"temperature":19}}] for day in DAYS}
                data["monday"]=[row]
                with self.assertRaises(ValueError): convert_schedule(data)
