import unittest, sys, pathlib, types, copy
from datetime import datetime, timezone, timedelta
package=types.ModuleType('advanced_tado');package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')];sys.modules.setdefault('advanced_tado',package)
from advanced_tado.preview import PreviewRuntime, forbidden_transport
class Store:
    data=None
    async def async_load(self): return copy.deepcopy(self.data)
    async def async_save(self,data): self.data=copy.deepcopy(data)
class TestPreview(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.store=Store(); self.r=PreviewRuntime(self.store); await self.r.load();self.now=datetime(2026,12,14,7,tzinfo=timezone.utc)
    async def test_no_hardware(self):
        self.assertEqual(await self.r.update(self.now,{'mode':'heat','target':20}),('preview','heat',15)); self.assertIsNone(self.r.controller.state.pending)
    async def test_manual(self):
        await self.r.manual(21,self.now);self.assertEqual(await self.r.update(self.now,None),('preview','heat',21))
    async def test_schedule(self):
        await self.r.schedule([dict(weekday=0,minute=360,temperature=19)],self.now);self.assertEqual(await self.r.update(self.now,None),('preview','heat',19))
    async def test_window(self):
        await self.r.manual(21,self.now);self.assertEqual(await self.r.update(self.now,None,True),('preview','off',None));self.assertEqual(await self.r.update(self.now,None,None),('preview','hold',None))
    async def test_restore(self):
        await self.r.manual(21,self.now);r=PreviewRuntime(self.store);await r.load();self.assertEqual(await r.update(self.now,None),('preview','heat',21))
    async def test_forbidden_transport(self):
        with self.assertRaises(RuntimeError): await forbidden_transport('heat',21)
    async def test_mode(self):
        await self.r.mode('off',self.now);self.assertEqual(await self.r.update(self.now,None),('preview','off',None))
