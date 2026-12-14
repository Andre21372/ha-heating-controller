"""Synthetic bridge polling: recovery, stale data and stop behavior."""
import pathlib
import sys
import types
import unittest
from unittest.mock import AsyncMock

package = types.ModuleType('advanced_tado')
package.__path__ = [str(pathlib.Path(__file__).parents[1] / 'custom_components' / 'advanced_tado')]
sys.modules.setdefault('advanced_tado', package)
from advanced_tado.tado.polling import LocalBridgePoller


class LocalPollingTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.now = 100
        self.connection = AsyncMock()
        self.connection.connect.return_value = [{'aid': 2, 'services': [
            {'iid': 10, 'type': '4A', 'characteristics': [
                {'iid': 11, 'type': '11', 'perms': ['pr']}]},
            {'iid': 20, 'type': '8A', 'characteristics': [
                {'iid': 11, 'type': '11', 'perms': ['pr']}]}
        ]}]
        self.connection.read.return_value = {(2, 11): {'value': 19.5}}
        self.poller = LocalBridgePoller(self.connection, 'bridge', {'example': 'synthetic'},
                                        lambda: self.now, initial_delay=5, maximum_delay=10)

    async def test_poll_reuse_and_stop(self):
        first = await self.poller.poll()
        self.assertEqual(first['observed_at'], 100)
        self.assertEqual(first['services'][0]['values'], {'temperature': 19.5})
        self.connection.read.assert_awaited_once_with([(2, 11)])
        first['services'][0]['fields'].clear()
        self.now += 1
        self.connection.read.return_value = {}
        second = await self.poller.poll()
        self.assertEqual(second['services'][0]['values'], {'temperature': None})
        self.connection.connect.assert_awaited_once()
        await self.poller.close()
        self.assertIsNone(await self.poller.poll())
        self.connection.close.assert_awaited_once()

    async def test_retry_backoff_reset(self):
        await self.poller.poll()
        self.connection.read.side_effect = OSError('offline')
        self.assertIsNone(await self.poller.poll())
        self.now = 104
        self.assertIsNone(await self.poller.poll())
        self.connection.connect.assert_awaited_once()
        self.now = 105
        self.connection.connect.side_effect = TimeoutError()
        self.assertIsNone(await self.poller.poll())
        self.now = 115
        self.assertIsNone(await self.poller.poll())
        self.now = 124
        self.assertIsNone(await self.poller.poll())
        self.assertEqual(self.connection.connect.await_count, 3)
        self.now = 125
        self.connection.connect.side_effect = None
        self.connection.read.side_effect = None
        self.assertIsNotNone(await self.poller.poll())
        self.connection.read.side_effect = OSError()
        self.assertIsNone(await self.poller.poll())
        self.now = 130
        self.connection.read.side_effect = None
        self.assertIsNotNone(await self.poller.poll())

    async def test_empty_inventory_and_nontransient_error(self):
        self.connection.connect.return_value = []
        self.assertEqual((await self.poller.poll())['services'], [])
        self.connection.read.assert_not_awaited()
        await self.poller.close()
        other = LocalBridgePoller(self.connection, 'bridge', {}, lambda: self.now)
        self.connection.connect.side_effect = ValueError('not Tado')
        with self.assertRaisesRegex(ValueError, 'not Tado'):
            await other.poll()
        self.assertEqual(self.connection.close.await_count, 2)
