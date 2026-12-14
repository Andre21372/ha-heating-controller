"""P19: passive schedule recommendation paths including DST and week rollover."""
import pathlib
import sys
import types
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.engine import Block
from advanced_tado.preheat import next_rise,recommendation

class PreheatAcceptance(unittest.TestCase):
    def setUp(self):
        self.tz=ZoneInfo('Europe/Amsterdam')
        self.now=datetime(2026,12,14,6,tzinfo=self.tz)
        self.blocks=[Block(0,0,16),Block(0,480,20),Block(0,1200,16)]
        self.quality={'status':'measured','margin_minutes':10}
    def plan(self,**kwargs):
        options=dict(blocks=self.blocks,now=self.now,current=18,rate=2,
                     rate_stamp=self.now.timestamp()-1,quality=self.quality,eligible=True)
        options.update(kwargs)
        return recommendation(**options)
    def test_p19_01_future_and_due_start(self):
        result=self.plan()
        self.assertEqual(result['status'],'planned')
        self.assertEqual(result['lead_minutes'],70)
        self.assertEqual(result['start_at'],self.now.replace(hour=6,minute=50).timestamp())
        self.assertEqual(self.plan(now=self.now.replace(hour=7))['status'],'start_due')
    def test_p19_02_ineligible_no_rise_and_already_warm(self):
        self.assertEqual(self.plan(eligible=False)['status'],'ineligible')
        self.assertEqual(self.plan(blocks=[])['status'],'no_rise')
        self.assertEqual(self.plan(blocks=[Block(0,0,20)])['status'],'no_rise')
        self.assertEqual(self.plan(current=20)['status'],'already_warm')
    def test_p19_03_missing_or_stale_evidence_and_excessive_lead(self):
        for kwargs in ({'current':None},{'rate':None},{'rate_stamp':None},
                       {'rate_stamp':0},{'rate_stamp':self.now.timestamp()+1},
                       {'quality':{'status':'insufficient_data','margin_minutes':10}},
                       {'quality':{'status':'measured','margin_minutes':None}}):
            with self.subTest(kwargs=kwargs):
                self.assertEqual(self.plan(**kwargs)['status'],'insufficient_data')
        self.assertEqual(self.plan(rate=.1)['status'],'lead_exceeds_limit')
    def test_p19_04_week_rollover_and_equal_blocks(self):
        now=datetime(2026,12,20,23,tzinfo=self.tz)
        blocks=[Block(6,0,16),Block(0,0,16),Block(0,60,20)]
        self.assertEqual(next_rise(blocks,now),(datetime(2026,12,21,1,tzinfo=self.tz).timestamp(),20))
    def test_p19_05_dst_gap_uses_effective_last_block(self):
        now=datetime(2026,3,29,1,30,tzinfo=self.tz)
        blocks=[Block(6,0,16),Block(6,130,21),Block(6,150,20)]
        self.assertEqual(next_rise(blocks,now),(datetime(2026,3,29,3,tzinfo=self.tz).timestamp(),20))
