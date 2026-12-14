"""Pure shared context tests."""
import pathlib,sys,types,unittest
from types import SimpleNamespace as NS
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.household import outdoor_celsius,household_outdoor
from advanced_tado.history import outdoor_history

class HouseholdContextTests(unittest.TestCase):
    def test_normalization(self):
        for value,unit,expected in [('8.5','°C',8.5),('50','°F',10),('unknown','°F',None),('200','°F',None),('100','°C',None),('8','K',None),(True,'°C',None),('nan','°C',None)]:
            self.assertEqual(outdoor_celsius(value,unit),expected)
    def test_shared_source_and_recorded_gaps(self):
        states=NS(async_all=lambda domain:[])
        self.assertIsNone(household_outdoor(states))
        states.async_all=lambda domain:[NS(attributes={}),NS(attributes={'advanced_tado_household':True,'outdoor_temperature':'32','outdoor_unit':'°F'})]
        self.assertEqual(household_outdoor(states),0)
        self.assertEqual(outdoor_history([(0,{}),(1,{'outdoor_temperature':8}),(2,{}),(3,{'outdoor_temperature':9}),(float('nan'),{})],1,2),[{'time':1,'outdoor_temperature':8},{'time':2,'outdoor_temperature':None}])
