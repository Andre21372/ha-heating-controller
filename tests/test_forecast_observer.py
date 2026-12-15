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

    async def test_p18_17_learning_requires_three_complete_cycles_and_is_causal(self):
        for i in range(3):
            start=1000+i*1000
            await self.update(start,heating=False)
            await self.update(start+60)
            self.assertIsNone(self.ledger.pending)
            await self.update(start+360,temp=18.5)
            await self.update(start+660,temp=19,heating=False)
            if i<2:
                self.assertIsNone(self.observer.rate)
        self.assertEqual(self.observer.rate,6)
        await self.update(4000,heating=False)
        await self.update(4060)
        self.assertEqual(self.ledger.pending['predicted_minutes'],20)

    async def test_p18_18_learning_rejects_short_low_gain_and_interrupted_cycles(self):
        for i,(elapsed,gain,interrupt) in enumerate([(120,1,False),(600,.1,False),(600,1,True)]):
            start=1000+i*2000
            await self.update(start,heating=False)
            await self.update(start+60)
            if interrupt:
                await self.update(start+120,eligible=False)
            await self.update(start+60+elapsed,temp=18+gain,heating=False)
        self.assertEqual(self.observer.learned_cycles,[])
        self.assertIsNone(self.observer.rate)

    async def test_p18_19_learning_discards_stale_cycles_and_bounds_history(self):
        self.observer.learned_cycles=[(1,99)]+[(100000,6)]*20
        await self.update(100001,heating=False)
        await self.update(100061)
        await self.update(100661,temp=19,heating=False)
        self.assertEqual(len(self.observer.learned_cycles),20)
        self.assertNotIn((1,99),self.observer.learned_cycles)
        self.assertEqual(self.observer.rate,6)

    async def test_p18_20_persistent_learning_restarts_without_active_continuity(self):
        store=Store()
        self.observer=ForecastObserver(self.ledger,store)
        await self.observer.load(1000)
        for i in range(3):
            start=1000+i*1000
            await self.update(start,heating=False)
            await self.update(start+60)
            await self.update(start+660,temp=19,heating=False)
        self.observer=ForecastObserver(self.ledger,store)
        await self.observer.load(4000)
        self.assertEqual(self.observer.rate,6)
        self.assertIsNone(self.observer.previous)
        self.assertIsNone(self.observer.active_cycle)
        await self.update(4010)
        self.assertIsNone(self.ledger.pending)
        await self.update(4020,heating=False)
        await self.update(4030)
        self.assertEqual(self.ledger.pending['predicted_minutes'],20)

    async def test_p18_21_restore_rejects_malformed_and_filters_expired_future_evidence(self):
        store=Store()
        self.observer=ForecastObserver(self.ledger,store)
        for data in ([],{}, {'cycles':{}},{'cycles':[1]},{'cycles':[[1]]},
                     {'cycles':[[None,2]]},{'cycles':[[1000,0]]}):
            store.data=data
            with self.assertRaises(ValueError):
                await self.observer.load(100000)
        store.data={'cycles':[[1,99],[99998,2],[99999,4],[100001,99]]}
        await self.observer.load(100000)
        self.assertEqual(self.observer.learned_cycles,[(99998,2),(99999,4)])
        self.assertIsNone(self.observer.rate)

    async def test_p18_22_expired_training_quorum_cannot_refresh_rate(self):
        self.observer.learned_cycles=[(1000,2),(2000,4),(3000,6)]
        self.observer.refresh_rate(3000)
        self.assertEqual(self.observer.rate,4)
        await self.update(88000,heating=False)
        await self.update(88060)
        self.assertIsNone(self.ledger.pending)
        self.assertIsNone(self.observer.rate)

    async def test_weather_archive_records_onset_and_excludes_missing_context(self):
        from advanced_tado.weather_learning import WeatherLearning
        store=Store()
        self.observer.weather=WeatherLearning(store)
        await self.observer.weather.load(1000)
        for start,outdoor in [(1000,0),(3000,None)]:
            await self.update(start,heating=False)
            await self.observer.update(start+60,{'temperature':18,'target':20,'outdoor_temperature':outdoor},eligible=True,heating=True)
            await self.observer.update(start+660,{'temperature':19,'target':20,'outdoor_temperature':9},eligible=True,heating=False)
        self.assertEqual(len(self.observer.weather.cycles),1)
        self.assertEqual(self.observer.weather.cycles[0]['outdoor_temperature'],0)
        restored=WeatherLearning(store)
        await restored.load(4000)
        self.assertEqual(restored.cycles,self.observer.weather.cycles)


    async def test_invalid_binary_activity_breaks_learning_and_pending_forecasts(self):
        for invalid in (None,1,0,'heating'):
            await self.asyncSetUp()
            await self.start()
            await self.update(1120,heating=invalid)
            self.assertIsNone(self.observer.previous)
            self.assertIsNone(self.observer.active_cycle)
            self.assertIsNone(self.ledger.pending)
            await self.update(1660,temp=20,heating=False)
            self.assertEqual(self.observer.learned_cycles,[])
            self.assertEqual(self.ledger.completed,[])
