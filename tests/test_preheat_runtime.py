"""P19: runtime recommendations use recent evidence, without mutating state."""
import pathlib
import sys
import types
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace as NS
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.engine import Block
from advanced_tado.preheat_runtime import room_preheat

class RoomPreheatAcceptance(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,12,14,6,tzinfo=timezone.utc)
        t=self.now.timestamp()
        self.runtime=NS(forecast=NS(learned_cycles=[(t-100,2),(t-200,2),(t-300,2),(t-90000,99),(t+1,99)]),
                        predictions=NS(completed=[{'observed':t-i-1,'error_minutes':-10} for i in range(5)],paired_completed=[]),
                        controller=NS(state=NS(blocks=[Block(0,0,16),Block(0,480,20)])))
    def test_p19_06_recent_evidence_and_passive_output(self):
        before=list(self.runtime.forecast.learned_cycles)
        result=room_preheat(self.runtime,self.now,{'temperature':18},eligible=True)
        self.assertEqual(result['paired_validation']['count'],0)
        self.assertEqual(result['learned_cycle_count'],3)
        self.assertEqual(result['learned_rate'],2)
        self.assertEqual(result['recommendation']['lead_minutes'],70)
        self.assertEqual(result['recommendation']['status'],'planned')
        self.assertEqual(self.runtime.forecast.learned_cycles,before)
    def test_p19_07_missing_evidence_and_ineligible_state(self):
        self.runtime.forecast.learned_cycles=[]
        result=room_preheat(self.runtime,self.now,None,eligible=True)
        self.assertEqual(result['paired_validation']['count'],0)
        self.assertIsNone(result['learned_rate'])
        self.assertEqual(result['recommendation']['status'],'insufficient_data')
        self.assertEqual(room_preheat(self.runtime,self.now,None,eligible=False)['recommendation']['status'],'ineligible')

    def test_p19_08_runtime_uses_separate_paired_evidence(self):
        t=self.now.timestamp()
        self.runtime.predictions.paired_completed=[{'observed':t-i-1,'error_minutes':20,'candidate_error_minutes':5} for i in range(20)]
        result=room_preheat(self.runtime,self.now,{'temperature':18},eligible=True)
        self.assertEqual(result['paired_validation']['count'],20)
        self.assertTrue(result['paired_validation']['qualified'])
        self.assertEqual(result['reliability']['count'],5)
        self.assertEqual(result['recommendation']['lead_minutes'],70)
