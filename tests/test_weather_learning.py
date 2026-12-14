"""Durability, deduplication, retention and conservative shadow qualification."""
import pathlib,sys,types,unittest
from unittest.mock import AsyncMock
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.weather_learning import WeatherLearning,RETENTION,valid_cycle

def cycle(start,gain=1,outdoor=2):
    return {'start':start,'end':start+3600,'gain':gain,'outdoor_temperature':outdoor}

class WeatherLearningTests(unittest.IsolatedAsyncioTestCase):
    async def test_store_reload_retention_dedup(self):
        stamp=RETENTION+100000
        store=AsyncMock()
        store.async_load.return_value=None
        archive=WeatherLearning(store)
        await archive.load(stamp)
        row=cycle(stamp-4000)
        await archive.merge(stamp,[row,row,cycle(0),cycle(stamp+1),{},None])
        self.assertEqual(len(archive.cycles),1)
        await archive.record(stamp,row)
        self.assertEqual(store.async_save.await_count,1)
        store.async_load.return_value=store.async_save.call_args.args[0]
        restored=WeatherLearning(store)
        await restored.load(stamp)
        self.assertEqual(restored.cycles,archive.cycles)
        self.assertEqual(restored.assess(stamp,2)['active_model'],'baseline')
        self.assertIsNone(restored.assess(stamp,None)['candidate_rate'])
        self.assertIsNone(valid_cycle({'start':0,'end':5,'gain':1,'outdoor_temperature':2}))
        store.async_load.return_value={'cycles':False}
        with self.assertRaises(ValueError):
            await restored.load(stamp)

    async def test_paired_qualification_never_activates(self):
        store=AsyncMock()
        archive=WeatherLearning(store)
        rows=[cycle(i*4000,1 if i%2==0 else 3,2 if i%2==0 else 7) for i in range(50)]
        await archive.merge(210000,rows)
        result=archive.assess(210000,2)
        self.assertTrue(result['qualified'])
        self.assertEqual(result['candidate_rate'],1)
        self.assertEqual(result['active_model'],'baseline')
        self.assertIsNone(archive.assess(210000,40)['candidate_rate'])
