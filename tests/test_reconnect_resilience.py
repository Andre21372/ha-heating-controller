"""Reconnect resilience with synthetic bridge data; no real pairing."""
import asyncio
import pathlib
import sys
import types
import unittest
from unittest.mock import AsyncMock

package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.tado.polling import LocalBridgePoller

class ReconnectResilienceTests(unittest.IsolatedAsyncioTestCase):
    async def test_transient_cleanup_failure_preserves_backoff_and_recovery(self):
        now=[100]
        connection=AsyncMock()
        connection.connect.side_effect=[OSError('offline'),[]]
        connection.close.side_effect=[TimeoutError('cleanup'),None]
        poller=LocalBridgePoller(connection,'synthetic',{},lambda:now[0])
        self.assertIsNone(await poller.poll())
        now[0]=104
        self.assertIsNone(await poller.poll())
        connection.connect.assert_awaited_once()
        now[0]=105
        self.assertEqual(await poller.poll(),{'observed_at':105,'services':[]})
        await poller.close()
        self.assertIsNone(await poller.poll())

    async def test_cleanup_failure_does_not_replace_original_error(self):
        connection=AsyncMock()
        for failure in (ValueError('bad inventory'),asyncio.CancelledError()):
            connection.connect.side_effect=failure
            connection.close.side_effect=OSError('cleanup')
            poller=LocalBridgePoller(connection,'synthetic',{},lambda:100)
            with self.assertRaises(type(failure)) as caught:
                await poller.poll()
            self.assertIs(caught.exception,failure)
        connection.connect.side_effect=None
        connection.connect.return_value=[]
        connection.close.side_effect=None
        self.assertEqual(await poller.poll(),{'observed_at':100,'services':[]})
        await poller.close()
