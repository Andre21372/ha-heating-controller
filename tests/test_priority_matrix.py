"""Acceptance matrix P10: all finite combinations of priority flags and modes."""
import itertools
import pathlib
import sys
import types
import unittest
from datetime import datetime, timezone, timedelta
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.engine import target

class PriorityAcceptance(unittest.TestCase):
    def test_p10_01_all_priority_combinations(self):
        # Ordered independent specification: first matching row determines outcome.
        for mode,window,vacation,away,boost in itertools.product(
                ('off','schedule','manual','unknown'),(True,False,None),(True,False),(True,False),(True,False)):
            expected=next(outcome for condition,outcome in (
                (mode=='off' or window is True,('off',None)),
                (window is None or mode=='unknown',('hold',None)),
                (vacation,('heat',12)),
                (away,('heat',10)),
                (boost,('heat',21)),
                (mode=='manual',('heat',20)),
                (True,('heat',15))) if condition)
            with self.subTest(mode=mode,window=window,vacation=vacation,away=away,boost=boost):
                self.assertEqual(target(mode=mode,window=window,vacation=vacation,away=away,boost=boost),expected)

    def test_p10_02_manual_deadline_priority_matrix(self):
        now=datetime(2026,12,14,12,tzinfo=timezone.utc)
        for deadline,window,vacation,away,boost in itertools.product(
                (None,now-timedelta(seconds=1),now,now+timedelta(seconds=1)),
                (True,False,None),(True,False),(True,False),(True,False)):
            expected=next(outcome for condition,outcome in (
                (window is True,('off',None)),
                (window is None,('hold',None)),
                (vacation,('heat',12)),
                (away,('heat',10)),
                (boost,('heat',21)),
                (deadline is None or deadline>now,('heat',20)),
                (True,('heat',15))) if condition)
            with self.subTest(deadline=deadline,window=window,vacation=vacation,away=away,boost=boost):
                self.assertEqual(target(mode='manual',window=window,vacation=vacation,away=away,boost=boost,deadline=deadline,now=now),expected)
