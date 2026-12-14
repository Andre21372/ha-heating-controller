"""P16: historical data contract; no recorder or device calls."""
import pathlib
import sys
import types
import unittest
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.history import normalize_history, period_start, reading

class HistoryAcceptance(unittest.TestCase):
    def test_p16_01_periods(self):
        for period,seconds in [('24h',86400),('7d',604800),('30d',2592000)]:
            self.assertEqual(period_start(3000000,period),3000000-seconds)
        with self.assertRaises(KeyError):
            period_start(3000000,'bad')

    def test_p16_02_values_and_gaps(self):
        rows=[(10,{'current_temperature':18,'target_temperature':20,'humidity':'45','cloud':{'heat_percentage':0}}),
              (20,{'current_temperature':'unavailable','target_temperature':None,'humidity':False,'cloud':{'heat_percentage':100}}),
              (30,{'current_temperature':float('nan'),'target_temperature':99,'humidity':-1,'cloud':{'heat_percentage':101}})]
        self.assertEqual(normalize_history(rows,10,30),[
            {'time':10,'current_temperature':18,'target_temperature':20,'humidity':45,'heat_percentage':0},
            {'time':20,'current_temperature':None,'target_temperature':None,'humidity':None,'heat_percentage':100},
            {'time':30,'current_temperature':None,'target_temperature':None,'humidity':None,'heat_percentage':None}])

    def test_p16_03_order_boundary_duplicates(self):
        rows=[(25,{'current_temperature':21}),(5,{'current_temperature':17}),
              (9,{'current_temperature':18}),(25,{'current_temperature':22}),
              (31,{'current_temperature':24}),(float('nan'),{}),(20,{'current_temperature':19})]
        result=normalize_history(rows,10,30)
        self.assertEqual([(r['time'],r['current_temperature']) for r in result],[(10,18),(20,19),(25,22)])

    def test_p16_04_empty_and_invalid_ranges(self):
        self.assertEqual(normalize_history([],10,30),[])
        self.assertEqual(normalize_history([(20,{})],10,30)[0]['time'],20)
        for start,end in [(10,10),(30,10),(float('nan'),30),(10,float('inf'))]:
            with self.assertRaises(ValueError):
                normalize_history([],start,end)

    def test_p16_05_metric_bounds(self):
        for value in (None,'unknown',True,float('inf'),-51,81):
            self.assertIsNone(reading(value,-50,80))
        self.assertEqual(reading(-50,-50,80),-50)
        self.assertEqual(reading(80,-50,80),80)
