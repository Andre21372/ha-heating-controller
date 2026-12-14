import unittest, sys, pathlib, types, copy, asyncio
from datetime import datetime, timezone, timedelta
package=types.ModuleType('advanced_tado');package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')];sys.modules.setdefault('advanced_tado',package)
from advanced_tado.controller import RoomController, Block
from advanced_tado.tado.local import LocalTransport
from types import SimpleNamespace
class Store:
    def __init__(self): self.data=None; self.fail=False
    async def async_load(self): return copy.deepcopy(self.data)
    async def async_save(self,data):
        if self.fail: raise OSError('disk')
        self.data=copy.deepcopy(data)
class TestController(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.store=Store(); self.calls=[]; self.now=datetime(2026,12,14,7,tzinfo=timezone.utc)
        async def send(a,v): self.calls.append((a,v))
        self.c=RoomController(self.store,send); await self.c.load(); self.c.enabled=True
        await self.c.schedule([Block(0,360,19),Block(0,540,18)],self.now)
    async def test_preserve_override(self):
        await self.c.manual(21,self.now,'1h'); end=self.c.state.deadline
        await self.c.manual(22,self.now+timedelta(minutes=5)); self.assertEqual(self.c.state.deadline,end)
    async def test_restore_and_expire(self):
        await self.c.manual(21,self.now,'30m'); await self.c.load()
        self.assertEqual(self.c.state.mode,'manual'); await self.c.reconcile(self.now+timedelta(minutes=30),{'mode':'heat','target':21}); self.assertEqual(self.c.state.mode,'schedule'); self.assertEqual(self.calls,[('heat',19)])
    async def test_durations(self):
        for duration,seconds in [('30m',1800),('1h',3600),('2h',7200),('next',7200),('today',61199),('unlimited',None)]:
            with self.subTest(duration=duration):
                await self.c.manual(21,self.now,duration); self.assertEqual(self.c.state.deadline,None if seconds is None else self.now.timestamp()+seconds)
    async def test_custom(self):
        with self.assertRaises(ValueError): await self.c.manual(21,self.now,'custom',self.now)
        await self.c.manual(21,self.now,'custom',self.now+timedelta(minutes=5)); self.assertEqual(self.c.state.deadline,self.now.timestamp()+300)
    async def test_preview(self):
        self.c.enabled=False; self.assertEqual(await self.c.reconcile(self.now,{'mode':'heat','target':10}),('preview','heat',19)); self.assertEqual(self.calls,[])
    async def test_off_and_unknown(self):
        await self.c.reconcile(self.now,{'mode':'heat','target':19},window=True); self.assertEqual(self.calls,[('off',None)])
        await self.c.reconcile(self.now,{'mode':'heat','target':19},window=None); self.assertEqual(len(self.calls),1)
    async def test_retries(self):
        for seconds in [0,29,30,89,90,209,210,999]: await self.c.reconcile(self.now+timedelta(seconds=seconds),{'mode':'heat','target':10})
        self.assertEqual(self.calls,[('heat',19)]*4)
    async def test_concurrent(self):
        await asyncio.gather(*[self.c.reconcile(self.now,{'mode':'heat','target':10}) for _ in range(10)]); self.assertEqual(len(self.calls),1)
    async def test_confirmation(self):
        await self.c.reconcile(self.now,{'mode':'heat','target':10}); await self.c.reconcile(self.now,{'mode':'heat','target':19}); self.assertIsNone(self.c.state.pending)
    async def test_storage_failure(self):
        self.store.fail=True
        with self.assertRaises(OSError): await self.c.reconcile(self.now,{'mode':'heat','target':10})
        self.assertEqual(self.calls,[]); self.assertIsNone(self.c.state.pending)
    async def test_external(self):
        self.assertTrue(await self.c.external(21,self.now,self.now)); self.assertEqual(self.c.state.deadline,self.now.timestamp()+7200)
        self.assertFalse(await self.c.external(22,self.now-timedelta(milliseconds=1),self.now))
    async def test_own_command(self):
        await self.c.reconcile(self.now,{'mode':'heat','target':10}); self.assertFalse(await self.c.external(19,self.now,self.now))
    async def test_external_guards(self):
        for kw in [dict(window=True),dict(window=None),dict(away=True),dict(vacation=True),dict(boost=True)]: self.assertFalse(await self.c.external(21,self.now,self.now,**kw))
    async def test_invalid_schedule(self):
        for b in [Block(7,0,20),Block(0,1440,20),Block(0,0,30)]:
            with self.assertRaises(ValueError): await self.c.schedule([b],self.now)
        with self.assertRaises(ValueError): await self.c.schedule([Block(0,0,20)]*2,self.now)
    async def test_local_transport(self):
        calls=[]
        async def call(*args,**kwargs): calls.append(args)
        hass=SimpleNamespace(states=SimpleNamespace(get=lambda _:SimpleNamespace(state='heat',attributes={})),services=SimpleNamespace(async_call=call))
        t=LocalTransport(hass,'climate.test',lambda:['climate.test'])
        with self.assertRaises(RuntimeError): await t('heat',20)
        t.enabled=True; await t('heat',20); await t('off',None); self.assertEqual(len(calls),2)
        t.allowed=lambda:[]
        with self.assertRaises(RuntimeError): await t('heat',20)
