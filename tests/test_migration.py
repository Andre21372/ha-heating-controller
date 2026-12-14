import unittest, sys, pathlib, types, copy
package=types.ModuleType('advanced_tado');package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')];sys.modules.setdefault('advanced_tado',package)
from advanced_tado.migration import DAYS,convert_schedule,minute
from advanced_tado.engine import Block
class TestMigration(unittest.TestCase):
    def setUp(self):
        self.h={day:[{'from':'00:00:00','to':'12:00:00','data':{'temperature':18}},{'from':'12:00:00','to':'24:00:00','data':{'temperature':18}}] for day in DAYS}
    def test_exact_boundaries(self):
        self.assertEqual(convert_schedule(self.h),[Block(day,m,18) for day in range(7) for m in (0,720)])
    def test_no_mutation(self):
        before=copy.deepcopy(self.h);convert_schedule(self.h);self.assertEqual(self.h,before)
    def test_gap(self):
        self.h['monday'][0]['to']='11:00:00'
        with self.assertRaises(ValueError):convert_schedule(self.h)
    def test_overlap(self):
        self.h['monday'][0]['to']='13:00:00'
        with self.assertRaises(ValueError):convert_schedule(self.h)
    def test_missing_data(self):
        self.h['monday'][0]['data']={}
        with self.assertRaises(ValueError):convert_schedule(self.h)
    def test_missing_day(self):
        del self.h['sunday']
        with self.assertRaises(ValueError):convert_schedule(self.h)
    def test_invalid_times(self):
        for value in ['25:00','24:01','12:00:30','09:60','9:00',None]:
            with self.subTest(value=value),self.assertRaises(ValueError):minute(value)
    def test_incomplete_day(self):
        self.h['monday'][-1]['to']='23:00:00'
        with self.assertRaises(ValueError):convert_schedule(self.h)
