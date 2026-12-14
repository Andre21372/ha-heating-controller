"""Exercise exceptional exits and recovery with deterministic offline doubles."""
import asyncio
import copy
import pathlib
import sys
import types
import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.controller import RoomController, Block
from advanced_tado.tado.auth import Auth, AuthError, Tokens
from advanced_tado.tado.cloud import Cloud, CloudUnavailable
from advanced_tado.runtime import CloudRuntime

class Store:
    def __init__(self): self.data=None; self.fail=False
    async def async_load(self): return copy.deepcopy(self.data)
    async def async_save(self,data):
        if self.fail: raise OSError('storage unavailable')
        self.data=copy.deepcopy(data)

class ControllerFailureBranches(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.store=Store()
        self.send=AsyncMock()
        self.c=RoomController(self.store,self.send,enabled=True)
        self.now=datetime(2026,12,14,7,tzinfo=timezone.utc)
        await self.c.load()
    async def test_external_persistence_failure_is_atomic(self):
        self.store.fail=True
        with self.assertRaises(OSError): await self.c.external(21,self.now,self.now)
        self.assertEqual(self.c.state.mode,'schedule')
        self.assertEqual(self.c.state.manual,20)
        self.store.fail=False
        self.assertTrue(await self.c.external(21,self.now,self.now))
    async def test_invalid_external_temperature_releases_lock(self):
        with self.assertRaises(ValueError): await self.c.external(100,self.now,self.now)
        self.assertFalse(self.c.lock.locked())
        self.assertTrue(await self.c.external(21,self.now,self.now))
    async def test_failed_expiry_save_does_not_send(self):
        await self.c.manual(21,self.now,'30m')
        self.store.fail=True
        with self.assertRaises(OSError):
            await self.c.reconcile(self.now+timedelta(minutes=30),{'mode':'heat','target':21})
        self.assertEqual(self.c.state.mode,'manual')
        self.send.assert_not_awaited()
    async def test_failed_confirmation_save_retains_pending(self):
        await self.c.reconcile(self.now,{'mode':'heat','target':10})
        self.store.fail=True
        with self.assertRaises(OSError): await self.c.reconcile(self.now,{'mode':'heat','target':15})
        self.assertIsNotNone(self.c.state.pending)
        self.store.fail=False
        self.assertEqual((await self.c.reconcile(self.now,{'mode':'heat','target':15}))[0],'confirmed')
        self.assertIsNone(self.c.state.pending)
        self.send.assert_awaited_once()
    async def test_send_cancellation_preserves_attempt(self):
        self.send.side_effect=asyncio.CancelledError
        with self.assertRaises(asyncio.CancelledError):
            await self.c.reconcile(self.now,{'mode':'heat','target':10})
        self.assertEqual(self.store.data['pending']['attempts'],1)
        self.assertFalse(self.c.lock.locked())
        self.send.side_effect=None
        self.assertEqual((await self.c.reconcile(self.now,{'mode':'heat','target':10}))[0],'blocked')
        self.send.assert_awaited_once()

class AuthFailureBranches(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.now=0
        self.post=AsyncMock(return_value=(200,{'device_code':'fake','user_code':'TEST','verification_uri':'https://example.invalid','expires_in':300}))
        self.persist=AsyncMock()
        self.a=Auth(self.post,self.persist,lambda:self.now)
    async def test_begin_transport_exception_releases_lock(self):
        self.post.side_effect=OSError('offline')
        with self.assertRaises(OSError): await self.a.begin()
        self.assertFalse(self.a.lock.locked())
        self.post.side_effect=None
        self.assertEqual((await self.a.begin())['user_code'],'TEST')
    async def test_poll_transport_exception_respects_interval(self):
        await self.a.begin(); self.now=5
        self.post.side_effect=OSError('offline')
        with self.assertRaises(OSError): await self.a.poll()
        self.assertIsNone(await self.a.poll())
        self.assertEqual(self.post.await_count,2)
    async def test_poll_token_save_failure_fails_closed(self):
        await self.a.begin(); self.now=5
        self.post.return_value=(200,{'access_token':'new','refresh_token':'new-r','expires_in':3600})
        self.persist.side_effect=OSError('disk')
        with self.assertRaises(OSError): await self.a.poll()
        self.assertTrue(self.a.refresh_uncertain)
        self.assertIsNone(self.a.tokens)
        with self.assertRaises(AuthError): await self.a.access()
    async def test_refresh_network_failure_blocks_reuse(self):
        self.a.tokens=Tokens('old','old-r',0)
        self.post.side_effect=OSError('offline')
        with self.assertRaises(OSError): await self.a.access()
        self.assertTrue(self.a.refresh_uncertain)
        with self.assertRaises(AuthError): await self.a.access()
        self.post.assert_awaited_once()
    async def test_refresh_persistence_failure_blocks_reuse(self):
        self.a.tokens=Tokens('old','old-r',0)
        self.post.return_value=(200,{'access_token':'new','refresh_token':'new-r','expires_in':3600})
        self.persist.side_effect=OSError('disk')
        with self.assertRaises(OSError): await self.a.access()
        with self.assertRaises(AuthError): await self.a.access()
        self.post.assert_awaited_once()
    async def test_parallel_refresh_rotates_once(self):
        self.a.tokens=Tokens('old','old-r',0)
        self.post.return_value=(200,{'access_token':'new','refresh_token':'new-r','expires_in':3600})
        self.assertEqual(await asyncio.gather(*[self.a.access() for _ in range(12)]),['new']*12)
        self.post.assert_awaited_once()
        self.persist.assert_awaited_once_with('new-r')

class CloudFailureBranches(unittest.IsolatedAsyncioTestCase):
    async def test_auth_failure_does_not_debit(self):
        auth=types.SimpleNamespace(access=AsyncMock(side_effect=AuthError('unauthorized')))
        get=AsyncMock()
        c=Cloud(get,auth,lambda:0)
        with self.assertRaises(AuthError): await c.read('/me')
        self.assertEqual(c.remaining,100)
        self.assertEqual(c.calls,0)
        self.assertFalse(c.lock.locked())
        get.assert_not_awaited()
    async def test_cancelled_transport_debits_and_releases_lock(self):
        auth=types.SimpleNamespace(access=AsyncMock(return_value='fake'))
        get=AsyncMock(side_effect=asyncio.CancelledError)
        c=Cloud(get,auth,lambda:0)
        with self.assertRaises(asyncio.CancelledError): await c.read('/me')
        self.assertEqual(c.remaining,99)
        self.assertFalse(c.lock.locked())
        self.assertEqual(c.cache,{})
    async def test_device_authorize_does_not_mark_refresh_uncertain(self):
        class Response:
            status=200
            async def __aenter__(self): return self
            async def __aexit__(self,*args): pass
            async def json(self,**kwargs): return {'device_code':'fake'}
        store=Store()
        session=types.SimpleNamespace(post=lambda *a,**k:Response())
        r=CloudRuntime(store,session,lambda:0)
        status,data=await r.post('https://example.invalid/device_authorize',{'scope':'offline_access'})
        self.assertEqual(status,200)
        self.assertEqual(data,{'device_code':'fake'})
        self.assertNotIn('refresh_uncertain',r.data)
        self.assertIsNone(store.data)

class ContextRegression(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.store=Store()
        self.send=AsyncMock()
        self.legacy=AsyncMock()
        self.c=RoomController(self.store,self.legacy,enabled=True,contextual_transport=self.send)
        self.now=datetime(2026,12,14,7,tzinfo=timezone.utc)
        await self.c.load()
    async def issue(self):
        await self.c.reconcile(self.now,{'mode':'heat','target':10})
        cid=self.send.await_args.args[2]
        self.assertEqual(self.store.data['contexts'],[[cid,self.now.timestamp()]])
        self.legacy.assert_not_awaited()
        return cid
    async def test_direct_context_feedback(self):
        cid=await self.issue()
        self.assertFalse(await self.c.external(22,self.now,self.now,context_id=cid))
        self.assertEqual(self.c.state.mode,'schedule')
    async def test_parent_context_feedback(self):
        cid=await self.issue()
        self.assertFalse(await self.c.external(22,self.now,self.now,parent_id=cid))
    async def test_context_survives_reload(self):
        cid=await self.issue()
        await self.c.load()
        self.assertFalse(await self.c.external(22,self.now,self.now,context_id=cid))
    async def test_unrelated_context_is_accepted(self):
        await self.issue()
        self.assertTrue(await self.c.external(22,self.now,self.now,context_id='unrelated'))
    async def test_expired_context_is_not_suppressed(self):
        cid=await self.issue()
        later=self.now+timedelta(seconds=181)
        self.assertTrue(await self.c.external(22,later,later,context_id=cid))
    async def test_context_is_persisted_before_failed_send(self):
        self.send.side_effect=OSError('offline')
        with self.assertRaises(OSError): await self.c.reconcile(self.now,{'mode':'heat','target':10})
        cid=self.send.await_args.args[2]
        self.assertEqual(self.store.data['contexts'][0][0],cid)
        self.assertFalse(await self.c.external(22,self.now,self.now,context_id=cid))
    async def test_storage_failure_prevents_context_send(self):
        self.store.fail=True
        with self.assertRaises(OSError): await self.c.reconcile(self.now,{'mode':'heat','target':10})
        self.send.assert_not_awaited()
        self.assertEqual(self.c.state.contexts,[])
    async def test_disabled_preview_never_sends_context(self):
        self.c.enabled=False
        self.assertEqual((await self.c.reconcile(self.now,{'mode':'heat','target':10}))[0],'preview')
        self.send.assert_not_awaited()
        self.assertEqual(self.c.state.contexts,[])

    async def test_invalid_persisted_context_rejected(self):
        for contexts in (None, {}, [[None,0]], [['',0]], [['id',float('nan')]], [['id']], [['id',True]]):
            with self.subTest(contexts=contexts):
                self.store.data={'contexts':contexts}
                with self.assertRaises(ValueError): await self.c.load()
        self.send.assert_not_awaited()
    async def test_concurrent_context_commands_are_unique_and_bounded(self):
        await asyncio.gather(*[self.c.reconcile(self.now,{'mode':'heat','target':10}) for _ in range(10)])
        self.send.assert_awaited_once()
        for i in range(1,10):
            later=self.now+timedelta(seconds=i)
            await self.c.manual(20 if i%2 else 21,later,'unlimited')
            await self.c.reconcile(later,{'mode':'heat','target':10})
        ids=[call.args[2] for call in self.send.await_args_list]
        self.assertEqual(len(ids),10)
        self.assertEqual(len(set(ids)),10)
        self.assertEqual([row[0] for row in self.c.state.contexts],ids[-8:])

class DecisionBoundaryRegression(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.now=datetime(2026,12,14,7,tzinfo=timezone.utc)
        self.store=Store()
        self.send=AsyncMock()
        self.c=RoomController(self.store,self.send,enabled=True)
        await self.c.load()
    async def test_custom_duration_missing_other_day_and_valid(self):
        for custom in (None,self.now+timedelta(days=1),self.now):
            with self.subTest(custom=custom):
                with self.assertRaises(ValueError):
                    await self.c.manual(21,self.now,'custom',custom)
                self.assertEqual(self.c.state.mode,'schedule')
        await self.c.manual(21,self.now,'custom',self.now+timedelta(minutes=1))
        self.assertEqual(self.c.state.deadline,self.now.timestamp()+60)
    async def test_mode_rejection_and_valid_transition(self):
        with self.assertRaises(ValueError):
            await self.c.mode('manual',self.now)
        await self.c.mode('off',self.now)
        self.assertEqual(self.c.state.mode,'off')
    async def test_external_expected_target_boundary(self):
        self.assertFalse(await self.c.external(15.24,self.now,self.now))
        self.assertTrue(await self.c.external(15.25,self.now,self.now))
    async def test_external_history_match_and_nonmatch(self):
        await self.c.reconcile(self.now,{'mode':'heat','target':10})
        await self.c.manual(21,self.now,'unlimited')
        self.assertFalse(await self.c.external(15,self.now,self.now))
        self.assertTrue(await self.c.external(22,self.now,self.now))
    async def test_preview_missing_actual_and_active(self):
        self.assertEqual((await self.c.reconcile(self.now,None))[0],'preview')
        self.assertEqual((await self.c.reconcile(self.now,{'mode':'heat','target':10}))[0],'sent')
        self.send.assert_awaited_once()
    async def test_retry_boundary(self):
        await self.c.reconcile(self.now,{'mode':'heat','target':10})
        self.assertEqual((await self.c.reconcile(self.now+timedelta(seconds=29),{'mode':'heat','target':10}))[0],'blocked')
        self.assertEqual((await self.c.reconcile(self.now+timedelta(seconds=30),{'mode':'heat','target':10}))[0],'sent')
    async def test_auth_poll_without_device_and_before_interval(self):
        post=AsyncMock(return_value=(200,{'device_code':'fake','user_code':'TEST','verification_uri':'https://example.invalid','expires_in':300}))
        auth=Auth(post,AsyncMock(),lambda:0)
        with self.assertRaises(AuthError):
            await auth.poll()
        await auth.begin()
        self.assertIsNone(await auth.poll())
        post.assert_awaited_once()
    async def test_auth_access_expiry_boundary(self):
        post=AsyncMock(return_value=(200,{'access_token':'new','refresh_token':'new-r','expires_in':3600}))
        auth=Auth(post,AsyncMock(),lambda:0)
        auth.tokens=Tokens('old','old-r',61)
        self.assertEqual(await auth.access(),'old')
        post.assert_not_awaited()
        auth.tokens=Tokens('old','old-r',60)
        self.assertEqual(await auth.access(),'new')
        post.assert_awaited_once()
    async def test_cloud_path_cache_and_reserve(self):
        auth=types.SimpleNamespace(access=AsyncMock(return_value='fake'))
        get=AsyncMock(return_value=(200,{},{}))
        cloud=Cloud(get,auth,lambda:0)
        with self.assertRaises(ValueError):
            await cloud.read('/invalid')
        await cloud.read('/me')
        cloud.remaining=cloud.reserve
        self.assertEqual(await cloud.read('/me'),{})
        with self.assertRaises(CloudUnavailable):
            await cloud.read('/homes/1/zones')
        get.assert_awaited_once()
