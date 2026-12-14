"""P18: isolated persistent passive forecast ledger acceptance."""
import asyncio
import copy
import pathlib
import sys
import types
import unittest
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.predictions import PredictionLedger, forecast_record, observed_record

class Store:
    def __init__(self):
        self.data=None
        self.fail=False
    async def async_load(self):
        return copy.deepcopy(self.data)
    async def async_save(self,data):
        if self.fail:
            raise OSError('synthetic disk failure')
        self.data=copy.deepcopy(data)

class PredictionAcceptance(unittest.IsolatedAsyncioTestCase):
    async def test_p18_01_prediction_is_frozen_across_restart(self):
        store=Store()
        ledger=PredictionLedger(store)
        await ledger.load()
        self.assertTrue(await ledger.record(1000,18,20,60))
        self.assertFalse(await ledger.record(1100,19,20,30))
        restored=PredictionLedger(store)
        await restored.load()
        self.assertEqual(restored.pending['predicted_minutes'],60)
        self.assertFalse(await restored.observe(900,21,continuous=True))
        self.assertFalse(await restored.observe(2000,19,continuous=True))
        self.assertTrue(await restored.observe(4300,20,continuous=True))
        self.assertIsNone(restored.pending)
        self.assertEqual(restored.completed[0]['actual_minutes'],55)
        self.assertEqual(restored.completed[0]['error_minutes'],5)
        await restored.load()
        self.assertEqual(len(restored.completed),1)

    async def test_p18_02_interrupted_observation_is_not_success(self):
        ledger=PredictionLedger(Store())
        await ledger.load()
        self.assertFalse(await ledger.observe(1000,20,continuous=True))
        await ledger.record(1000,18,20,60)
        self.assertFalse(await ledger.observe(4600,20,continuous=False))
        self.assertEqual(ledger.completed,[])
        self.assertIsNone(ledger.pending)

    async def test_p18_03_twenty_latest_and_concurrent_completion(self):
        store=Store()
        ledger=PredictionLedger(store)
        await ledger.load()
        for i in range(25):
            now=1000+i*5000
            self.assertTrue(await ledger.record(now,18,20,60))
            results=await asyncio.gather(*(ledger.observe(now+3600,20,continuous=True) for _ in range(3)))
            self.assertEqual(results.count(True),1)
        await ledger.load()
        self.assertEqual(len(ledger.completed),20)
        self.assertEqual(ledger.completed[0]['created'],26000)
        self.assertEqual(ledger.completed[-1]['created'],121000)

    async def test_p18_04_invalid_forecasts_and_duplicate_completion(self):
        for args in [(None,18,20,60),(1000,18,20,float('nan')),(1000,20,20,60),(1000,18,20,0),(1000,18,26,60)]:
            with self.assertRaises(ValueError):
                forecast_record(*args)
        record=forecast_record(1000,18,20,60)
        complete=observed_record(record,4600,20)
        self.assertIsNone(observed_record(complete,4700,21))
        with self.assertRaises(ValueError):
            observed_record(record,4600,None)

    async def test_p18_05_storage_failure_does_not_mutate_forecast(self):
        store=Store()
        ledger=PredictionLedger(store)
        await ledger.load()
        store.fail=True
        with self.assertRaises(OSError):
            await ledger.record(1000,18,20,60)
        self.assertIsNone(ledger.pending)
        store.fail=False
        await ledger.record(1000,18,20,60)
        store.fail=True
        with self.assertRaises(OSError):
            await ledger.observe(4600,20,continuous=True)
        self.assertIsNotNone(ledger.pending)
        self.assertEqual(ledger.completed,[])
