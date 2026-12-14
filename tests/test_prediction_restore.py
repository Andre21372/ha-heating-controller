"""P18: validation of persisted forecast records."""
import pathlib
import sys
import types
import unittest
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.predictions import forecast_record,observed_record,restore_ledger

class PredictionRestoreAcceptance(unittest.TestCase):
    def test_p18_07_invalid_ledger_shapes(self):
        for data in (None,[],{}, {'pending':None,'completed':{}},
                     {'pending':False,'completed':[]},
                     {'pending':None,'completed':[False]}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                restore_ledger(data)

    def test_p18_08_inconsistent_stored_records(self):
        record=forecast_record(1000,18,20,60)
        finished=observed_record(record,4300,20)
        for data in ({'pending':{**record,'error_minutes':1},'completed':[]},
                     {'pending':None,'completed':[{**finished,'observed':900}]},
                     {'pending':None,'completed':[{**finished,'actual_minutes':99}]},
                     {'pending':None,'completed':[record]}):
            with self.subTest(data=data),self.assertRaises(ValueError):
                restore_ledger(data)
        self.assertEqual(restore_ledger({'pending':record,'completed':[finished]}),(record,[finished],[]))
