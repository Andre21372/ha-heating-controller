"""P08/P09: deterministic schedule and elapsed override acceptance."""
import copy
import pathlib
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from unittest.mock import AsyncMock
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.engine import Block, schedule_target, next_deadline
from advanced_tado.controller import RoomController

ZONE=ZoneInfo('Europe/Amsterdam')
class Store:
    data=None
    async def async_load(self):
        return copy.deepcopy(self.data)
    async def async_save(self,data):
        self.data=copy.deepcopy(data)

class TimeAcceptance(unittest.IsolatedAsyncioTestCase):
    async def test_p08_01_all_week_five_minute_boundaries(self):
        start=datetime(2026,12,14,tzinfo=timezone.utc)
        blocks=[Block(d,m,15+d+(m//720)*0.5) for d in range(7) for m in (0,720)]
        for i in range(0,7*1440,5):
            now=start+timedelta(minutes=i)
            self.assertEqual(schedule_target(blocks,now),15+i//1440+((i%1440)//720)*0.5)
            expected=now.replace(hour=12,minute=0) if now.hour<12 else now.replace(hour=23,minute=59,second=59)
            self.assertEqual(next_deadline(blocks,now),expected)
        self.assertEqual(schedule_target(blocks,start+timedelta(days=7)),15)

    async def test_p08_02_sparse_week_rollover(self):
        blocks=[Block(0,420,21),Block(6,1320,16)]
        monday=datetime(2026,12,14,tzinfo=ZONE)
        for minutes,value in [(0,16),(419,16),(420,21),(421,21),(6*1440+1319,21),(6*1440+1320,16),(7*1440,16)]:
            self.assertEqual(schedule_target(blocks,monday+timedelta(minutes=minutes)),value)

    async def test_p09_01_elapsed_duration_across_dst_and_reload(self):
        # Actual elapsed seconds, not wall-clock subtraction.
        for start in (datetime(2026,3,29,1,45,tzinfo=ZONE),
                      datetime(2026,10,25,2,45,tzinfo=ZONE,fold=0)):
            for duration,seconds in [('30m',1800),('1h',3600),('2h',7200)]:
                with self.subTest(start=start,duration=duration):
                    store=Store()
                    send=AsyncMock()
                    c=RoomController(store,send)
                    await c.load()
                    await c.manual(22,start,duration)
                    expiry=start.timestamp()+seconds
                    self.assertEqual(c.state.deadline,expiry)
                    restored=RoomController(store,send)
                    await restored.load()
                    before=datetime.fromtimestamp(expiry-1,ZONE)
                    self.assertEqual(await restored.reconcile(before,None),('preview','heat',22))
                    await restored.manual(23,before)
                    self.assertEqual(restored.state.deadline,expiry)
                    self.assertEqual(await restored.reconcile(datetime.fromtimestamp(expiry,ZONE),None),('preview','heat',15))
                    self.assertEqual(restored.state.mode,'schedule')
                    self.assertIsNone(restored.state.deadline)
                    send.assert_not_awaited()

    async def test_p09_02_end_of_day_dst_elapsed_seconds(self):
        for day,seconds in [(datetime(2026,3,29,tzinfo=ZONE),23*3600-1),
                            (datetime(2026,10,25,tzinfo=ZONE),25*3600-1)]:
            c=RoomController(Store(),AsyncMock())
            await c.load()
            await c.manual(21,day,'today')
            self.assertEqual(c.state.deadline,day.timestamp()+seconds)
            self.assertEqual((await c.reconcile(datetime.fromtimestamp(c.state.deadline,ZONE),None))[2],15)

    async def test_p09_03_unlimited_override_across_week_and_dst(self):
        c=RoomController(Store(),AsyncMock())
        start=datetime(2026,3,28,23,59,tzinfo=ZONE)
        await c.load()
        await c.manual(22,start,'unlimited')
        await c.load()
        self.assertEqual(await c.reconcile(start+timedelta(days=8),None),('preview','heat',22))
        self.assertIsNone(c.state.deadline)
        await c.mode('schedule',start+timedelta(days=8))
        self.assertEqual(await c.reconcile(start+timedelta(days=8),None),('preview','heat',15))

    async def test_p08_03_spring_gap_collapses_to_first_valid_minute(self):
        blocks=[Block(5,1320,16),Block(6,120,18),Block(6,150,20),Block(6,240,21)]
        before=datetime(2026,3,29,1,59,tzinfo=ZONE)
        after=datetime(2026,3,29,3,0,tzinfo=ZONE)
        self.assertEqual(schedule_target(blocks,before),16)
        self.assertEqual(next_deadline(blocks,before).timestamp(),after.timestamp())
        self.assertEqual(schedule_target(blocks,after),20)
        self.assertEqual(next_deadline(blocks,after).hour,4)
        self.assertEqual(schedule_target(blocks,after.replace(hour=4)),21)

    async def test_p08_04_autumn_first_occurrence_no_clock_reversal(self):
        blocks=[Block(5,1320,16),Block(6,150,20),Block(6,180,21)]
        before=datetime(2026,10,25,2,29,tzinfo=ZONE,fold=0)
        first=datetime(2026,10,25,2,30,tzinfo=ZONE,fold=0)
        repeated=datetime(2026,10,25,2,0,tzinfo=ZONE,fold=1)
        self.assertEqual(schedule_target(blocks,before),16)
        self.assertEqual(next_deadline(blocks,before).timestamp(),first.timestamp())
        self.assertEqual(schedule_target(blocks,first),20)
        self.assertEqual(schedule_target(blocks,repeated),20)
        self.assertEqual(next_deadline(blocks,repeated).hour,3)
        self.assertEqual(schedule_target(blocks,repeated.replace(hour=3,fold=0)),21)

    async def test_p09_04_next_override_expires_at_actual_spring_boundary(self):
        c=RoomController(Store(),AsyncMock())
        start=datetime(2026,3,29,1,45,tzinfo=ZONE)
        end=datetime(2026,3,29,3,0,tzinfo=ZONE)
        await c.load()
        await c.schedule([Block(6,150,19)],start)
        await c.manual(22,start,'next')
        self.assertEqual(c.state.deadline,end.timestamp())
        self.assertEqual((await c.reconcile(datetime.fromtimestamp(end.timestamp()-1,ZONE),None))[2],22)
        self.assertEqual((await c.reconcile(end,None))[2],19)

    async def test_p09_05_next_override_does_not_repeat_autumn_block(self):
        c=RoomController(Store(),AsyncMock())
        start=datetime(2026,10,25,2,15,tzinfo=ZONE,fold=1)
        end=datetime(2026,10,25,3,0,tzinfo=ZONE)
        await c.load()
        await c.schedule([Block(6,150,19),Block(6,180,18)],start)
        await c.manual(22,start,'next')
        self.assertEqual(c.state.deadline,end.timestamp())
        self.assertEqual((await c.reconcile(end,None))[2],18)
