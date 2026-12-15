"""Synthetic discovery contract; no network or physical devices."""
import pathlib
import sys
import types
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

package = types.ModuleType("advanced_tado")
package.__path__ = [str(pathlib.Path(__file__).parents[1] / "custom_components" / "advanced_tado")]
sys.modules.setdefault("advanced_tado", package)
from advanced_tado.tado.discovery import discover_bridge_candidates, scan_local_bridges, _ignore_service_event, verify_local_bridge


class DiscoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_candidate_filter_and_identity(self):
        def row(identity, name, model="", kind="_hap._tcp.local."):
            return SimpleNamespace(description=SimpleNamespace(
                id=identity, name=name, model=model, type=kind))

        async def scan():
            for item in (
                row("AA:BB:CC:DD:EE:01", "Tado bridge"),
                row("aa:bb:cc:dd:ee:01", "Tado updated"),
                row("AA:BB:CC:DD:EE:02", "Bridge", "tado°"),
                row("AA:BB:CC:DD:EE:03", "Other"),
                row("invalid", "Tado"),
                row("AA:BB:CC:DD:EE:04", "Tado", kind="_hap._udp.local."),
            ):
                yield item

        controller = Mock()
        controller.async_discover.side_effect = scan
        self.assertEqual(await discover_bridge_candidates(controller), {
            "aa:bb:cc:dd:ee:01": {"id": "aa:bb:cc:dd:ee:01", "name": "Tado updated", "model": ""},
            "aa:bb:cc:dd:ee:02": {"id": "aa:bb:cc:dd:ee:02", "name": "Bridge", "model": "tado°"},
        })
        controller.async_discover.assert_called_once_with()
        self.assertEqual(len(controller.mock_calls), 1)


    async def test_scan_lifecycle_and_failures(self):
        zc = SimpleNamespace(zeroconf=object())
        browser = Mock()
        browser.async_cancel = AsyncMock()
        module = types.ModuleType("zeroconf.asyncio")
        module.AsyncServiceBrowser = Mock(return_value=browser)
        controller = Mock()
        controller.async_start = AsyncMock()
        controller.async_stop = AsyncMock()

        async def scan():
            yield SimpleNamespace(description=SimpleNamespace(
                id="AA:BB:CC:DD:EE:01", name="Tado", model="", type="_hap._tcp.local."))

        controller.async_discover.side_effect = scan
        with patch.dict(sys.modules, {"zeroconf.asyncio": module}), patch(
                "advanced_tado.tado.direct.ip_controller_factory", return_value=lambda: controller):
            result = await scan_local_bridges(zc, settle=0)
            self.assertEqual(list(result), ["aa:bb:cc:dd:ee:01"])
            module.AsyncServiceBrowser.assert_called_once_with(
                zc.zeroconf, "_hap._tcp.local.", handlers=[_ignore_service_event])
            controller.async_stop.assert_awaited_once()
            browser.async_cancel.assert_awaited_once()
            self.assertIsNone(_ignore_service_event(None, None, None, None))
            controller.async_start.side_effect = OSError("offline")
            with self.assertRaises(OSError):
                await scan_local_bridges(zc, settle=0)
            self.assertEqual(controller.async_stop.await_count, 2)
            self.assertEqual(browser.async_cancel.await_count, 2)
            controller.async_start.side_effect = None
            controller.async_stop.side_effect = OSError("stop failed")
            with self.assertRaises(OSError):
                await scan_local_bridges(zc, settle=0)
            self.assertEqual(browser.async_cancel.await_count, 3)


    async def test_authorized_probe_lifecycle(self):
        identity = "aa:bb:cc:dd:ee:01"
        credentials = dict(Connection="IP", AccessoryPairingID=identity,
                           AccessoryLTPK="ab"*32, iOSDeviceLTSK="cd"*32,
                           iOSDeviceLTPK="ef"*32, iOSPairingId="synthetic",
                           AccessoryIP="192.168.1.20", AccessoryPort=12345)
        zc = SimpleNamespace(zeroconf=object())
        browser = Mock()
        browser.async_cancel = AsyncMock()
        module = types.ModuleType("zeroconf.asyncio")
        module.AsyncServiceBrowser = Mock(return_value=browser)
        connection = object()
        factory = Mock()
        with patch.dict(sys.modules, {"zeroconf.asyncio": module}), patch(
                "advanced_tado.tado.direct.ip_controller_factory", return_value=factory), patch(
                "advanced_tado.tado.direct.DirectTadoConnection", return_value=connection) as create, patch(
                "advanced_tado.tado.room_source.inspect_room_services",
                new=AsyncMock(return_value={(2, 3): {"name": "Synthetic"}})) as probe:
            with self.assertRaises(ValueError):
                await verify_local_bridge(zc, identity, credentials)
            module.AsyncServiceBrowser.assert_not_called()
            result = await verify_local_bridge(zc, identity, credentials, confirmed=True)
            self.assertEqual(result, {(2, 3): {"name": "Synthetic"}})
            create.assert_called_once_with(factory)
            probe.assert_awaited_once_with(connection, identity, credentials, set())
            browser.async_cancel.assert_awaited_once()
            probe.side_effect = OSError("offline")
            with self.assertRaises(OSError):
                await verify_local_bridge(zc, identity, credentials, confirmed=True)
            self.assertEqual(browser.async_cancel.await_count, 2)
