"""Weather evidence is optional and chronological; no fabricated weather."""
import pathlib,sys,types,unittest
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.weather_analysis import compare_weather,weather_band

def cycle(start,rate):
    return {'start':start,'end':start+3600,'duration_seconds':3600,'gain':rate,'degrees_per_hour':rate}

class WeatherAnalysisTests(unittest.TestCase):
    def test_missing_and_invalid_onset(self):
        cycles=[cycle(0,1),cycle(4000,2),cycle(8000,3)]
        result=compare_weather(cycles,[{'time':1,'outdoor_temperature':4},{'time':4000,'outdoor_temperature':None},{'time':8000,'outdoor_temperature':-1}])
        self.assertEqual(result['measured_cycles'],1)
        self.assertEqual(result['bands'],[{'minimum':-5,'maximum':0,'count':1,'rate':3}])
        self.assertEqual(result['status'],'insufficient_data')
        self.assertIsNone(result['weather_mae'])
        self.assertEqual(weather_band(0),0)
    def test_paired_chronological_holdouts(self):
        cycles=[cycle(i*4000,1 if i%2==0 else 3) for i in range(12)]
        outdoor=[{'time':row['start'],'outdoor_temperature':-2 if i%2==0 else 7} for i,row in enumerate(cycles)]
        result=compare_weather(list(reversed(cycles)),outdoor)
        self.assertEqual(result['validation_count'],6)
        self.assertEqual(result['status'],'measured')
        self.assertEqual(result['weather_mae'],0)
        self.assertGreater(result['baseline_mae'],0)
        self.assertEqual([band['count'] for band in result['bands']],[6,6])
    def test_overlapping_cycles_never_train_on_future_completion(self):
        cycles=[cycle(i*100,1) for i in range(8)]
        result=compare_weather(cycles,[{'time':row['start'],'outdoor_temperature':5} for row in cycles])
        self.assertEqual(result['validation_count'],0)
        self.assertEqual(result['status'],'insufficient_data')
