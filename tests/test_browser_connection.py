"""Synthetic browser ownership, without a network or aiohomekit."""
import pathlib
import sys
import types
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

package = types.ModuleType("advanced_tado")
package.__path__ = [str(pathlib.Path(__file__).parents[1] / "custom_components" / "advanced_tado")]
sys.modules.setdefault("advanced_tado", package)
from advanced_tado.tado.browser_connection import BrowserConnection


class BrowserConnectionTests(unittest.IsolatedAsyncioTestCase):
    async def test_lifecycle_and_retry(self):
        zc = SimpleNamespace(zeroconf=object())
        browser = Mock(async_cancel=AsyncMock())
        module = types.ModuleType("zeroconf.asyncio")
        module.AsyncServiceBrowser = Mock(return_value=browser)
        connection = AsyncMock()
        connection.connect.return_value = ["inventory"]
        connection.read.return_value = {"reading": 20}
        wrapper = BrowserConnection(zc)
        with patch.dict(sys.modules, {"zeroconf.asyncio": module}), patch(
                "advanced_tado.tado.browser_connection.ip_controller_factory", return_value=Mock()), patch(
                "advanced_tado.tado.browser_connection.DirectTadoConnection", return_value=connection):
            with self.assertRaises(RuntimeError):
                await wrapper.read([])
            await wrapper.close()
            self.assertEqual(await wrapper.connect("bridge", {}), ["inventory"])
            with self.assertRaises(RuntimeError):
                await wrapper.connect("bridge", {})
            self.assertEqual(await wrapper.read([(2, 3)]), {"reading": 20})
            connection.read.assert_awaited_once_with([(2, 3)])
            browser.async_cancel.assert_not_awaited()
            await wrapper.close()
            browser.async_cancel.assert_awaited_once()
            connection.connect.side_effect = OSError("offline")
            with self.assertRaises(OSError):
                await wrapper.connect("bridge", {})
            self.assertEqual(browser.async_cancel.await_count, 2)
            connection.connect.side_effect = None
            await wrapper.connect("bridge", {})
            connection.close.side_effect = OSError("close failed")
            with self.assertRaises(OSError):
                await wrapper.close()
            self.assertEqual(browser.async_cancel.await_count, 3)
            await wrapper.close()
