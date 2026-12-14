"""Prospective paired forecasts are frozen, persisted and scored on identical outcomes."""
import pathlib,sys,types,unittest
from unittest.mock import AsyncMock
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.predictions import PredictionLedger
from advanced_tado.paired_validation import paired_validation
from advanced_tado.weather_learning import WeatherLearning
from advanced_tado.forecast_observer import ForecastObserver

class PairedTests(unittest.IsolatedAsyncioTestCase):
    async def test_frozen_pair_survives_reload_and_scores_same_outcome(self):
        store=AsyncMock()
        store.async_load.return_value=None
        ledger=PredictionLedger(store)
        await ledger.load()
        archive=WeatherLearning(AsyncMock())
        await archive.merge(15000,[{'start':i*4000,'end':i*4000+3600,'gain':3,'outdoor_temperature':2} for i in range(3)])
        observer=ForecastObserver(ledger)
        observer.weather=archive
        observer.learn(2,15000)
        async def sample(stamp,temp,heating,outdoor=2):
            await observer.update(stamp,{'temperature':temp,'target':20,'outdoor_temperature':outdoor},eligible=True,heating=heating)
        await sample(15000,18,False)
        await sample(15060,18,True)
        self.assertEqual(ledger.pending['predicted_minutes'],60)
        self.assertEqual(ledger.pending['candidate_minutes'],40)
        await sample(15660,18.5,True,20)
        await sample(16260,19,True,20)
        await sample(16860,19.5,True,20)
        await sample(17460,20,False,20)
        self.assertEqual(ledger.completed[0]['actual_minutes'],40)
        self.assertEqual(ledger.completed[0]['candidate_error_minutes'],0)
        store.async_load.return_value=store.async_save.call_args.args[0]
        restored=PredictionLedger(store)
        await restored.load()
        self.assertEqual(restored.completed,ledger.completed)
        self.assertEqual(paired_validation(restored.completed,17460)['count'],1)
        self.assertFalse(paired_validation(restored.completed,17460)['qualified'])
        self.assertIsNone(archive.shadow_rate(15000,None))
        self.assertIsNone(archive.shadow_rate(15000,40))
        self.assertIsNone(archive.shadow_rate(3000000,2))

    async def test_candidate_too_slow_and_interruption(self):
        ledger=PredictionLedger(AsyncMock())
        observer=ForecastObserver(ledger)
        observer.weather=WeatherLearning(AsyncMock())
        await observer.weather.merge(15000,[{'start':i*4000,'end':i*4000+3600,'gain':0.5,'outdoor_temperature':2} for i in range(3)])
        observer.learn(2,15000)
        await observer.update(15000,{'temperature':10,'target':20},eligible=True,heating=False)
        await observer.update(15060,{'temperature':10,'target':20,'outdoor_temperature':2},eligible=True,heating=True)
        self.assertEqual(ledger.pending['candidate_minutes'],1200)
        await observer.update(15120,{},eligible=False,heating=None)
        self.assertIsNone(ledger.pending)
        self.assertEqual(ledger.completed,[])
        observer.learn(2,16000)
        await observer.update(16000,{'temperature':5,'target':20},eligible=True,heating=False)
        await observer.update(16060,{'temperature':5,'target':20,'outdoor_temperature':2},eligible=True,heating=True)
        self.assertNotIn('candidate_minutes',ledger.pending)

    def test_paired_qualification_uses_same_recent_outcomes(self):
        rows=[{'observed':i+1,'error_minutes':20,'candidate_error_minutes':5} for i in range(20)]
        result=paired_validation(rows+[{'observed':21,'error_minutes':0}],30)
        self.assertEqual(result['count'],20)
        self.assertTrue(result['qualified'])
        self.assertEqual(result['weather']['mae_minutes'],5)
        self.assertFalse(paired_validation([{**r,'error_minutes':0} for r in rows],30)['qualified'])
        self.assertFalse(paired_validation([{**r,'candidate_error_minutes':19} for r in rows],30)['qualified'])
        self.assertEqual(paired_validation(rows,3000000)['count'],0)

    async def test_paired_evidence_survives_unpaired_predictions_and_restart(self):
        store=AsyncMock()
        store.async_load.return_value=None
        ledger=PredictionLedger(store)
        await ledger.load()
        for i in range(41):
            stamp=1000+i*5000
            await ledger.record(stamp,18,20,80,candidate_minutes=60 if i<20 else None)
            await ledger.observe(stamp+3600,20,continuous=True)
        self.assertEqual(len(ledger.completed),20)
        self.assertEqual(len(ledger.paired_completed),20)
        self.assertTrue(paired_validation(ledger.paired_completed,204600)['qualified'])
        store.async_load.return_value=store.async_save.call_args.args[0]
        restored=PredictionLedger(store)
        await restored.load()
        self.assertEqual(restored.paired_completed,ledger.paired_completed)
        await restored.record(3000000,18,20,80)
        await restored.observe(3003600,20,continuous=True)
        self.assertEqual(restored.paired_completed,[])

    async def test_legacy_pair_migration_and_invalid_new_storage(self):
        store=AsyncMock()
        ledger=PredictionLedger(store)
        await ledger.record(1000,18,20,80,candidate_minutes=60)
        await ledger.observe(4600,20,continuous=True)
        legacy={'pending':None,'completed':ledger.completed}
        store.async_load.return_value=legacy
        await ledger.load()
        self.assertEqual(ledger.paired_completed,ledger.completed)
        for invalid in [None, [{}]]:
            store.async_load.return_value={**legacy,'paired_completed':invalid}
            with self.assertRaises(ValueError):
                await ledger.load()
        await ledger.record(5000,18,20,80)
        await ledger.observe(8600,20,continuous=True)
        store.async_load.return_value={**legacy,'paired_completed':[ledger.completed[-1]]}
        with self.assertRaises(ValueError):
            await ledger.load()
