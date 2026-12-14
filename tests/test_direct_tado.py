"""Synthetic tests: no network or production pairing access."""
import unittest
from unittest.mock import AsyncMock, Mock, patch
import pathlib
import sys
import types

package = types.ModuleType('advanced_tado')
package.__path__ = [str(pathlib.Path(__file__).parents[1] / 'custom_components' / 'advanced_tado')]
sys.modules.setdefault('advanced_tado', package)
from advanced_tado.tado.direct import DirectTadoSession, DirectTadoConnection, ip_controller_factory


def accessories(manufacturer='tado°', service='3E', characteristic='20'):
    return [{'aid': 1, 'services': [{'type': service, 'characteristics': [
        {'type': characteristic, 'value': manufacturer}]}]}]


class DirectTadoTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.pairing = Mock()
        self.pairing.list_accessories_and_characteristics = AsyncMock(return_value=accessories())
        self.pairing.get_characteristics = AsyncMock(return_value={(2, 3): {'value': 19.5}})
        self.pairing.close = AsyncMock()
        self.controller = Mock()
        self.controller.load_pairing.return_value = self.pairing
        self.session = DirectTadoSession(self.controller)

    async def test_authorized_read_only_connection(self):
        credentials = {'Connection': 'IP', 'nested': {'example': 'synthetic'}}
        result = await self.session.connect('bridge', credentials)
        loaded = self.controller.load_pairing.call_args.args[1]
        self.assertEqual(loaded, credentials)
        self.assertIsNot(loaded['nested'], credentials['nested'])
        result.clear()
        self.assertEqual(self.pairing.list_accessories_and_characteristics.return_value, accessories())
        self.assertEqual(await self.session.read([(2, 3)]), {(2, 3): {'value': 19.5}})
        self.pairing.get_characteristics.assert_awaited_once_with([(2, 3)])
        with self.assertRaisesRegex(RuntimeError, 'already connected'):
            await self.session.connect('bridge', credentials)
        await self.session.close()
        await self.session.close()
        self.pairing.close.assert_awaited_once()
        with self.assertRaisesRegex(RuntimeError, 'not connected'):
            await self.session.read([(2, 3)])

    async def test_reject_foreign_and_unverified_accessories(self):
        for result in (accessories('Other'), accessories('tado', '4A'),
                       accessories('tado', '3E', '23'), []):
            self.pairing.list_accessories_and_characteristics.return_value = result
            with self.assertRaisesRegex(ValueError, 'Not a verified Tado'):
                await self.session.connect('bridge', {})
        self.assertEqual(self.pairing.close.await_count, 4)
        self.pairing.get_characteristics.assert_not_awaited()

    async def test_full_uuid_and_failed_connection_recovery(self):
        self.pairing.list_accessories_and_characteristics.side_effect = OSError('offline')
        with self.assertRaises(OSError):
            await self.session.connect('bridge', {})
        self.pairing.close.assert_awaited_once()
        self.pairing.list_accessories_and_characteristics.side_effect = None
        self.pairing.list_accessories_and_characteristics.return_value = accessories(
            'Tado GmbH', '0000003e-0000-1000-8000-0026bb765291',
            '00000020-0000-1000-8000-0026bb765291')
        await self.session.connect('bridge', {})
        self.pairing.get_characteristics.side_effect = OSError('offline')
        with self.assertRaises(OSError):
            await self.session.read([(2, 3)])
        await self.session.close()
        self.assertEqual(self.pairing.close.await_count, 2)


class DirectConnectionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        DirectTadoTests.setUp(self)
        self.controller.async_start = AsyncMock()
        self.controller.async_stop = AsyncMock()
        self.connection = DirectTadoConnection(lambda: self.controller)

    async def test_lifecycle_and_reconnect(self):
        with self.assertRaisesRegex(RuntimeError, 'not open'):
            await self.connection.read([(2, 3)])
        await self.connection.close()
        with self.assertRaisesRegex(ValueError, 'Only HomeKit IP'):
            await self.connection.connect('bridge', {'Connection': 'BLE'})
        self.controller.async_start.assert_not_awaited()
        await self.connection.connect('bridge', {})
        self.controller.async_start.assert_awaited_once()
        self.assertEqual(self.controller.load_pairing.call_args.args[1], {'Connection': 'IP'})
        with self.assertRaisesRegex(RuntimeError, 'already open'):
            await self.connection.connect('bridge', {})
        self.assertEqual(await self.connection.read([(2, 3)]), {(2, 3): {'value': 19.5}})
        await self.connection.close()
        await self.connection.close()
        self.controller.async_stop.assert_awaited_once()
        await self.connection.connect('bridge', {})
        await self.connection.close()
        self.assertEqual(self.controller.async_stop.await_count, 2)

    async def test_start_or_verification_failure_cleanup(self):
        self.controller.async_start.side_effect = OSError('startup failed')
        with self.assertRaises(OSError):
            await self.connection.connect('bridge', {})
        self.controller.async_stop.assert_awaited_once()
        self.controller.async_start.side_effect = None
        self.pairing.list_accessories_and_characteristics.return_value = []
        with self.assertRaisesRegex(ValueError, 'Not a verified Tado'):
            await self.connection.connect('bridge', {})
        self.assertEqual(self.controller.async_stop.await_count, 2)
        self.pairing.close.assert_awaited_once()

    async def test_close_failure_still_stops_controller(self):
        await self.connection.connect('bridge', {})
        self.pairing.close.side_effect = OSError('close failed')
        with self.assertRaises(OSError):
            await self.connection.close()
        self.controller.async_stop.assert_awaited_once()
        await self.connection.close()

    def test_factory_shared_api(self):
        cache_module = types.ModuleType('aiohomekit.characteristic_cache')
        ip_module = types.ModuleType('aiohomekit.controller.ip.controller')
        cache_module.CharacteristicCacheMemory = Mock()
        ip_module.IpController = Mock()
        zc = object()
        with patch.dict(sys.modules, {'aiohomekit.characteristic_cache': cache_module,
                                     'aiohomekit.controller.ip.controller': ip_module}):
            factory = ip_controller_factory(zc)
            self.assertIs(factory(), ip_module.IpController.return_value)
            ip_module.IpController.assert_called_once_with(
                char_cache=cache_module.CharacteristicCacheMemory.return_value,
                zeroconf_instance=zc)
