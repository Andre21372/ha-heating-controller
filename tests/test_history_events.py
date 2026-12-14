"""P16: only observed transitions, not fabricated boundary or missing-data events."""
import pathlib
import sys
import types
import unittest
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.history_events import observed_events

class HistoryEventAcceptance(unittest.TestCase):
    def test_p16_09_observed_transitions_and_actual_target(self):
        rows=[(90,{'window':'off','away':'off','target_temperature':18}),
              (110,{'window':'on','away':'on','target_temperature':20}),
              (120,{'window':'off','away':'off','target_temperature':20})]
        self.assertEqual(observed_events(rows,100,130),[
            {'time':110,'kind':'window_on'},{'time':110,'kind':'away_on'},
            {'time':110,'kind':'target_changed','value':20},
            {'time':120,'kind':'window_off'},{'time':120,'kind':'away_off'}])
    def test_p16_10_unknown_boundary_duplicates_and_future(self):
        rows=[(float('nan'),{}),(101,{'window':'on','target_temperature':20}),
              (105,{'window':'unknown','target_temperature':None}),
              (110,{'window':'off','target_temperature':18}),
              (115,{'window':'on','target_temperature':21}),
              (115,{'window':'off','target_temperature':18}),
              (140,{'window':'on','target_temperature':22})]
        self.assertEqual(observed_events(rows,100,130),[])
