"""P11/P12: deterministic event ordering and serialized persistence."""
import asyncio
import copy
import pathlib
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.controller import RoomController

class Store:
    data=None
    async def async_load(self):
        return copy.deepcopy(self.data)
    async def async_save(self,data):
        self.data=copy.deepcopy(data)

class OrderingAcceptance(unittest.IsolatedAsyncioTestCase):
    async def test_p11_02_newer_manual_edit_rejects_delayed_event(self):
        now=datetime(2026,12,14,12,tzinfo=timezone.utc)
        c=RoomController(Store(),AsyncMock())
        await c.load()
        await c.manual(21,now,'1h')
        deadline=c.state.deadline
        self.assertFalse(await c.external(24,now-timedelta(seconds=1),now))
        self.assertEqual(c.state.manual,21)
        self.assertEqual(c.state.deadline,deadline)

    async def test_p12_02_concurrent_reconcile_only_one_command(self):
        now=datetime(2026,12,14,12,tzinfo=timezone.utc)
        store=Store()
        send=AsyncMock()
        c=RoomController(store,send,enabled=True,contextual_transport=send)
        await c.load()
        results=await asyncio.gather(*(c.reconcile(now,{'mode':'heat','target':19}) for _ in range(32)))
        self.assertEqual(results.count(('sent','heat',15)),1)
        self.assertEqual(results.count(('blocked','heat',15)),31)
        send.assert_awaited_once()
        self.assertEqual(store.data['pending']['attempts'],1)
        self.assertEqual(len(store.data['contexts']),1)
        self.assertEqual(send.await_args.args[2],store.data['contexts'][0][0])

    async def test_p12_03_restart_preserves_retry_and_feedback_guard(self):
        now=datetime(2026,12,14,12,tzinfo=timezone.utc)
        store=Store()
        send=AsyncMock()
        c=RoomController(store,send,enabled=True,contextual_transport=send)
        await c.load()
        await c.reconcile(now,{'mode':'heat','target':19})
        context=store.data['contexts'][0][0]
        restored=RoomController(store,send,enabled=True,contextual_transport=send)
        await restored.load()
        later=now+timedelta(seconds=5)
        self.assertFalse(await restored.external(24,later,later,parent_id=context))
        self.assertEqual(await restored.reconcile(later,{'mode':'heat','target':19}),('blocked','heat',15))
        self.assertEqual(await restored.reconcile(later,{'mode':'heat','target':15}),('confirmed','heat',15))
        self.assertIsNone(store.data['pending'])
        send.assert_awaited_once()
