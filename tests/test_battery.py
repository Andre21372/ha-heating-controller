"""Battery thresholds retain zero and distinguish unknown measurements."""
import pathlib
import sys
import types
import unittest
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.battery import battery_status, tado_battery_device_ids

class BatteryAcceptance(unittest.TestCase):
    def test_p20_01_threshold_and_unknown(self):
        rows=battery_status([(str(i),'Knob','SN',v) for i,v in enumerate([0,10,10.1,100,None,'unknown',101,True])])
        self.assertEqual([r['percentage'] for r in rows],[0,10,10.1,100,None,None,None,None])
        self.assertEqual([r['low'] for r in rows],[True,True,False,False,False,False,False,False])
        self.assertEqual(rows[0]['serial'],'SN')

    def test_p20_03_custom_threshold(self):
        rows=battery_status([('a','Knob',None,15),('b','Knob',None,16)],15)
        self.assertEqual([r['low'] for r in rows],[True,False])

    def test_p20_07_extra_device_validation(self):
        devices={key:types.SimpleNamespace(manufacturer=value) for key,value in [('a','Tado GmbH'),('b','tado°'),('c','Other'),('d',None)]}
        self.assertEqual(tado_battery_device_ids(['a','b','a','c','d','missing'],devices.get),{'a','b'})
        self.assertEqual(tado_battery_device_ids([],devices.get),set())
