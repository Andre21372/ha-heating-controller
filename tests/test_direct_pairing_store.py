"""Private store contract; synthetic credentials and mocked storage only."""
import pathlib
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

package = types.ModuleType("advanced_tado")
package.__path__ = [str(pathlib.Path(__file__).parents[1] / "custom_components" / "advanced_tado")]
sys.modules.setdefault("advanced_tado", package)
from advanced_tado.tado.pairing_store import PairingStore, private_pairing_store


class PairingStorageTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.identity = "aa:bb:cc:dd:ee:01"
        self.data = dict(Connection="IP", AccessoryPairingID=self.identity,
                         AccessoryLTPK="ab"*32, iOSDeviceLTSK="cd"*32,
                         iOSDeviceLTPK="ef"*32, iOSPairingId="synthetic",
                         AccessoryIP="192.168.1.20", AccessoryPort=12345)
        self.store = Mock()
        self.store.async_load = AsyncMock(return_value=None)
        self.store.async_save = AsyncMock()
        self.store.async_remove = AsyncMock()
        self.vault = PairingStore(self.store, self.identity)

    async def test_store_lifecycle_and_validation(self):
        self.assertIsNone(await self.vault.load())
        with self.assertRaises(ValueError):
            await self.vault.save(self.data)
        self.store.async_save.assert_not_awaited()
        await self.vault.save(dict(self.data, ignored="secret"), confirmed=True)
        self.store.async_save.assert_awaited_once_with(self.data)
        self.store.async_load.return_value = self.data
        loaded = await self.vault.load()
        self.assertEqual(loaded, self.data)
        self.assertIsNot(loaded, self.data)
        self.store.async_load.return_value = dict(self.data, AccessoryPairingID="aa:bb:cc:dd:ee:02")
        with self.assertRaises(ValueError):
            await self.vault.load()
        await self.vault.remove()
        self.store.async_remove.assert_awaited_once()

    async def test_storage_errors_propagate(self):
        for method, call in (
            (self.store.async_save, lambda: self.vault.save(self.data, confirmed=True)),
            (self.store.async_load, self.vault.load),
            (self.store.async_remove, self.vault.remove),
        ):
            method.side_effect = OSError("storage failure")
            with self.assertRaises(OSError):
                await call()

    def test_private_atomic_factory(self):
        module = types.ModuleType("homeassistant.helpers.storage")
        module.Store = Mock(return_value=self.store)
        hass = object()
        with patch.dict(sys.modules, {"homeassistant.helpers.storage": module}):
            for identity in (None, "../invalid"):
                with self.assertRaises(ValueError):
                    private_pairing_store(hass, identity)
            module.Store.assert_not_called()
            vault = private_pairing_store(hass, self.identity.upper())
            self.assertIsInstance(vault, PairingStore)
            module.Store.assert_called_once_with(
                hass, 1, "advanced_tado.pairing.aabbccddee01", private=True, atomic_writes=True)
