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
