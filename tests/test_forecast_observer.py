"""P18: passive forecast observation state machine."""
import copy
import pathlib
import sys
import types
import unittest
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.predictions import PredictionLedger
from advanced_tado.forecast_observer import ForecastObserver

class Store:
    data=None
    async def async_load(self): return copy.deepcopy(self.data)
    async def async_save(self,data): self.data=copy.deepcopy(data)

class ForecastObserverAcceptance(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.ledger=PredictionLedger(Store())
        await self.ledger.load()
        self.observer=ForecastObserver(self.ledger)
    async def update(self,t,temp=18,target=20,eligible=True,heating=True):
        await self.observer.update(t,{'temperature':temp,'target':target},eligible=eligible,heating=heating)
    async def start(self):
        self.observer.learn(2,1000)
        await self.update(1000,heating=False)
        await self.update(1060)
        self.assertIsNotNone(self.ledger.pending)
    async def test_p18_09_onset_completion_and_duplicate_observation(self):
        await self.start()
        self.assertEqual(self.ledger.pending['predicted_minutes'],60)
        await self.update(1060,temp=20)
        self.assertIsNotNone(self.ledger.pending)
        for t in (1660,2260,2860,3460):
            await self.update(t,temp=19)
        await self.update(4360,temp=20,heating=False)
        self.assertEqual(self.ledger.completed[0]['actual_minutes'],55)
        self.assertEqual(self.ledger.completed[0]['error_minutes'],5)
    async def test_p18_10_interruptions(self):
        for kwargs,t in [({'target':21},1120),({'eligible':False},1120),({'heating':False},1120),({'temp':None},1120),({},2000)]:
            await self.asyncSetUp()
            await self.start()
            await self.update(t,**kwargs)
            self.assertIsNone(self.ledger.pending)
            self.assertEqual(self.ledger.completed,[])
    async def test_p18_11_no_forecast_without_recent_valid_rate_and_onset(self):
        await self.update(1000,heating=False)
        await self.update(1060)
        self.assertIsNone(self.ledger.pending)
        self.observer.learn(2,0)
        await self.update(90000,heating=False)
        await self.update(90060)
        self.assertIsNone(self.ledger.pending)
        self.observer.learn(0.01,90060)
        await self.update(90120,heating=False)
        await self.update(90180)
        self.assertIsNone(self.ledger.pending)
        self.observer.learn(2,90180)
        await self.update(90240,temp=20,heating=False)
        await self.update(90300,temp=20)
        self.assertIsNone(self.ledger.pending)
    async def test_p18_12_reload_and_expiry_do_not_invent_continuity(self):
        await self.start()
        self.observer=ForecastObserver(self.ledger)
        await self.update(1120,temp=20)
        self.assertIsNone(self.ledger.pending)
        self.assertEqual(self.ledger.completed,[])
        await self.ledger.record(1000,18,20,60)
        self.observer.previous=(88000,20,True)
        await self.update(88060,temp=20)
        self.assertIsNone(self.ledger.pending)
        self.assertEqual(self.ledger.completed,[])
