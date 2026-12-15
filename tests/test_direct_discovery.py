"""Synthetic discovery contract; no network or physical devices."""
import pathlib
import sys
import types
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

package = types.ModuleType("advanced_tado")
package.__path__ = [str(pathlib.Path(__file__).parents[1] / "custom_components" / "advanced_tado")]
sys.modules.setdefault("advanced_tado", package)
from advanced_tado.tado.discovery import discover_bridge_candidates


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
