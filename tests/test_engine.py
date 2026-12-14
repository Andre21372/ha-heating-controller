import unittest, importlib.util, sys
from pathlib import Path
from datetime import datetime, timezone
spec=importlib.util.spec_from_file_location('engine',Path(__file__).parents[1]/'custom_components/advanced_tado/engine.py'); e=importlib.util.module_from_spec(spec);sys.modules['engine']=e;spec.loader.exec_module(e)
class TestEngine(unittest.TestCase):
 def test_priority(self):
  for args,expected in [({},('heat',15)),({'window':True,'vacation':True},('off',None)),({'mode':'off','boost':True},('off',None)),({'window':None},('hold',None)),({'mode':'unknown'},('hold',None)),({'vacation':True,'away':True,'boost':True},('heat',12)),({'away':True,'boost':True},('heat',10)),({'boost':True},('heat',21)),({'mode':'manual'},('heat',20)),({'scheduled':100},('heat',25)),({'scheduled':0},('heat',5)),({'scheduled':'bad'},('heat',15)),({'scheduled':float('nan')},('heat',15))]:
   with self.subTest(args=args): self.assertEqual(e.target(**args),expected)
 def test_retry(self):
  for count,elapsed,expected in [(0,0,True),(1,29,False),(1,30,True),(2,59,False),(2,60,True),(3,119,False),(3,120,True),(4,999,False),(1.5,999,False),(-1,999,False),(1,-1,False)]:
   with self.subTest(count=count,elapsed=elapsed): self.assertEqual(e.retry_allowed(count,elapsed),expected)
 def test_schedule(self):
  now=datetime(2026,12,14,7,tzinfo=timezone.utc); blocks=[e.Block(0,360,20),e.Block(0,540,18),e.Block(6,1320,16)]
  self.assertEqual(e.schedule_target(blocks,now),20);self.assertEqual(e.schedule_target(blocks,now.replace(hour=1)),16);self.assertEqual(e.schedule_target([],now),15);self.assertEqual(e.next_deadline(blocks,now).hour,9);self.assertEqual(e.next_deadline(blocks,now.replace(hour=23)).second,59)
  self.assertEqual(e.target(mode='manual',deadline=now,now=now,scheduled=18),('heat',18))
