"""P18: reliability uses completed actual forecasts, not historical backtests."""
import pathlib
import sys
import types
import unittest
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.reliability import reliability

class ReliabilityAcceptance(unittest.TestCase):
    def test_p18_24_insufficient_evidence_is_not_zero_accuracy(self):
        for rows in ([],[{'observed':100,'error_minutes':0}]*4):
            result=reliability(rows,200)
            self.assertEqual(result['status'],'insufficient_data')
            self.assertIsNone(result['mae_minutes'])
            self.assertIsNone(result['margin_minutes'])
    def test_p18_25_signed_error_and_empirical_margin(self):
        rows=[{'observed':100+i,'error_minutes':e} for i,e in enumerate([-20,-10,0,10,20])]
        result=reliability(rows,200)
        self.assertEqual(result,{'count':5,'status':'measured','mae_minutes':12,
            'bias_minutes':0,'within_tolerance_percent':60,'tolerance_minutes':10,'margin_minutes':10})
    def test_p18_26_invalid_stale_and_future_observations(self):
        rows=[{}, {'observed':None,'error_minutes':1},{'observed':100,'error_minutes':float('nan')},
              {'observed':1,'error_minutes':2},{'observed':4000001,'error_minutes':2},
              {'observed':3999999,'error_minutes':0}]
        self.assertEqual(reliability(rows,4000000)['count'],1)
    def test_p18_27_latest_twenty_and_no_unnecessary_margin(self):
        rows=[{'observed':100+i,'error_minutes':-100 if i<5 else 5} for i in range(25)]
        result=reliability(list(reversed(rows)),200)
        self.assertEqual(result['count'],20)
        self.assertEqual(result['mae_minutes'],5)
        self.assertEqual(result['bias_minutes'],5)
        self.assertEqual(result['margin_minutes'],0)
        self.assertEqual(result['within_tolerance_percent'],100)
