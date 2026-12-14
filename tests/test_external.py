"""Isolated event adapter paths; real HA event integration remains separately tested."""
import pathlib, sys, types, unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock
from types import SimpleNamespace as NS
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.external import observe_external

class ExternalEvents(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.now=datetime(2026,12,14,7,tzinfo=timezone.utc)
        self.controller=NS(external=AsyncMock(return_value=True))
        self.entity='climate.synthetic'
    def state(self,target=19,mode='heat'):
        return NS(state=mode,attributes={'temperature':target},context=NS(id='context',parent_id='parent'))
    def event(self,old,new,entity=None):
        return NS(data={'entity_id':entity or self.entity,'old_state':old,'new_state':new},time_fired=self.now)
    async def check(self,event,window=False):
        return await observe_external(self.controller,event,self.entity,self.now,window)
    async def test_forward_context_and_window(self):
        self.assertTrue(await self.check(self.event(self.state(),self.state(21)),None))
        self.controller.external.assert_awaited_once_with(21.0,self.now,self.now,window=None,away=False,vacation=False,boost=False,context_id='context',parent_id='parent')
    async def test_controller_rejection_propagated(self):
        self.controller.external.return_value=False
        self.assertFalse(await self.check(self.event(self.state(),self.state(21))))
    async def test_periodic_and_unrelated_events(self):
        for event in (None,self.now,self.event(self.state(),self.state(21),'climate.other')):
            self.assertFalse(await self.check(event))
        self.controller.external.assert_not_awaited()
    async def test_unavailable_or_missing_state(self):
        for old,new in ((None,self.state()),(self.state(),None),(self.state(mode='unavailable'),self.state(21)),(self.state(),self.state(mode='unknown'))):
            self.assertFalse(await self.check(self.event(old,new)))
        self.controller.external.assert_not_awaited()
    async def test_same_target_and_off(self):
        for new in (self.state(),self.state(21,'off')):
            self.assertFalse(await self.check(self.event(self.state(),new)))
        self.controller.external.assert_not_awaited()
    async def test_invalid_previous_or_new_target(self):
        for invalid in (None,True,'21',99,float('nan')):
            for old,new in ((self.state(invalid),self.state(21)),(self.state(),self.state(invalid))):
                self.assertFalse(await self.check(self.event(old,new)))
        self.controller.external.assert_not_awaited()
