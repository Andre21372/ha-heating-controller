"""P17: passive cycle recognition and estimation with synthetic evidence."""
import pathlib
import sys
import types
import unittest
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.analytics import heating_cycles, summarize

def row(t,temp=18,target=21,power=50):
    return {'time':t,'current_temperature':temp,'target_temperature':target,'heat_percentage':power}

def complete(start=0,gain=1):
    return [row(start,power=0),row(start+60),row(start+360,18+gain/2),row(start+660,18+gain,power=0)]

class AnalyticsAcceptance(unittest.TestCase):
    def test_p17_01_completed_cycle(self):
        cycles=heating_cycles(complete())
        self.assertEqual(len(cycles),1)
        self.assertEqual(cycles[0],{'start':60,'end':660,'duration_seconds':600,'gain':1,'degrees_per_hour':6})

    def test_p17_02_partial_and_invalid_cycles(self):
        for rows in ([],complete()[1:],complete()[:-1],
                     [row(0,power=0),row(60),row(660,18.1,power=0)],
                     [row(0,power=0),row(60),row(120,19,power=0)],
                     [row(0,power=0),row(60),row(1800,19,power=0)],
                     [row(0,power=0),row(60),row(360,target=22),row(660,19,target=22,power=0)],
                     [row(0,power=0),row(60),row(360,temp=None),row(660,19,power=0)],
                     [row(0,power=0),row(60),row(60),row(660,19,power=0)]):
            with self.subTest(rows=rows):
                self.assertEqual(heating_cycles(rows),[])

    def test_p17_03_recovery_after_missing_measurement(self):
        rows=[row(0,power=0),row(60),row(120,power=None)]+complete(1000)
        self.assertEqual(len(heating_cycles(rows)),1)
        self.assertEqual(heating_cycles(rows)[0]['start'],1060)

    def test_p17_04_median_estimate_and_minimum_evidence(self):
        cycles=heating_cycles(complete(0,1)+complete(1000,2)+complete(2000,0.5))
        self.assertEqual(len(cycles),3)
        self.assertEqual(summarize(cycles[:2],18,21)['status'],'insufficient_data')
        self.assertEqual(summarize(cycles,18,21),{'cycle_count':3,'rate':6,'estimated_minutes':30,'status':'estimated'})
        self.assertEqual(summarize(cycles,22,21)['estimated_minutes'],0)

    def test_p17_05_invalid_prediction_inputs(self):
        cycles=[{'degrees_per_hour':6}]*3
        for current,desired in [(None,21),(18,None),(float('nan'),21),(18,26)]:
            self.assertEqual(summarize(cycles,current,desired)['status'],'invalid_input')
        self.assertEqual(summarize([{'degrees_per_hour':0}]*3,18,21)['status'],'invalid_input')


class PredictionAcceptance(unittest.TestCase):
    def test_p17_06_chronological_backtest_no_future_leakage(self):
        from advanced_tado.analytics import backtest
        cycles=heating_cycles(complete(0,1)+complete(1000,1)+complete(2000,1)+complete(3000,2)+complete(4000,0.5))
        results=backtest(list(reversed(cycles)))
        self.assertEqual(len(results),2)
        self.assertEqual(results[0],{'start':3060,'end':3660,'predicted_minutes':20,'actual_minutes':10,'error_minutes':10,'absolute_error_minutes':10})
        self.assertEqual(results[1]['predicted_minutes'],5)
        self.assertEqual(results[1]['error_minutes'],-5)

    def test_p17_07_overlapping_cycles_excluded_from_training(self):
        from advanced_tado.analytics import backtest
        cycles=heating_cycles(complete(0)+complete(1000)+complete(2000)+complete(3000))
        overlapping={**cycles[2],'end':cycles[3]['start']+1}
        self.assertEqual(backtest([cycles[0],cycles[1],overlapping,cycles[3]]),[])
        self.assertEqual(len(backtest(cycles)),1)

    def test_p17_08_latest_twenty_observations(self):
        from advanced_tado.analytics import backtest
        cycles=heating_cycles([row for i in range(25) for row in complete(i*1000)])
        results=backtest(cycles)
        self.assertEqual(len(results),20)
        self.assertEqual(results[0]['start'],5060)
        self.assertEqual(results[-1]['start'],24060)
        self.assertTrue(all(r['error_minutes']==0 for r in results))

    def test_p17_09_measured_errors_and_insufficient_evidence(self):
        from advanced_tado.analytics import prediction_quality
        self.assertEqual(prediction_quality([]),{'count':0,'mae_minutes':None,'bias_minutes':None,'status':'insufficient_data'})
        results=[{'error_minutes':10,'absolute_error_minutes':10},
                 {'error_minutes':-5,'absolute_error_minutes':5},
                 {'error_minutes':1,'absolute_error_minutes':1}]
        self.assertEqual(prediction_quality(results[:2])['status'],'insufficient_data')
        self.assertEqual(prediction_quality(results),{'count':3,'mae_minutes':5.3,'bias_minutes':2.0,'status':'measured'})


class DirectActivityAcceptance(unittest.TestCase):
    def test_direct_binary_cycles_and_chronological_predictions(self):
        from advanced_tado.analytics import backtest
        rows=[]
        for i in range(6):
            for point in complete(i*1000):
                rows.append({**point,'heating':point['heat_percentage']>0,'heat_percentage':None})
        cycles=heating_cycles(rows)
        self.assertEqual(len(cycles),6)
        self.assertEqual(summarize(cycles,18,21)['estimated_minutes'],30)
        self.assertEqual(len(backtest(cycles)),3)
        self.assertTrue(all(result['error_minutes']==0 for result in backtest(cycles)))

    def test_direct_unknown_and_invalid_activity_do_not_infer_cycles(self):
        for unknown in (None,0,1,'on'):
            rows=[{**point,'heating':point['heat_percentage']>0} for point in complete()]
            rows[2]['heating']=unknown
            self.assertEqual(heating_cycles(rows),[])
        for rows in (complete()[1:],complete()[:-1]):
            self.assertEqual(heating_cycles([{**point,'heating':point['heat_percentage']>0} for point in rows]),[])
