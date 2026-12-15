"""Local room source must never fabricate a physical observation or write."""
import pathlib
import sys
import types
import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, Mock

package = types.ModuleType('advanced_tado')
package.__path__ = [str(pathlib.Path(__file__).parents[1] / 'custom_components' / 'advanced_tado')]
sys.modules.setdefault('advanced_tado', package)
from advanced_tado.tado.room_source import room_snapshot, available_room_services, inspect_room_services, RoomSelection, DirectRoomRuntime, direct_room_identity, load_direct_room, SharedBridgeRuntime, BridgeRuntimeRegistry, load_shared_bridge
from advanced_tado.preview import PreviewRuntime


class RoomSourceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.row = {'aid': 2, 'iid': 10, 'kind': '4A', 'values': {
            'temperature': 19.5, 'target': 21, 'humidity': 45,
            'target_state': 1, 'heating_state': 1}}
        self.observation = {'observed_at': 100, 'services': [self.row]}

    def test_explicit_mapping_and_freshness(self):
        self.assertEqual(room_snapshot(self.observation, (2, 10), 100),
                         {'temperature': 19.5, 'target': 21, 'humidity': 45,
                          'mode': 'heat', 'heating': True})
        for stamp in (99, 221):
            self.assertIsNone(room_snapshot(self.observation, (2, 10), stamp))
        self.assertIsNone(room_snapshot(None, (2, 10), 100))
        self.assertIsNone(room_snapshot(self.observation, (3, 10), 100))
        self.assertIsNone(room_snapshot(self.observation, (2, 11), 100))
        self.row['kind'] = '8A'
        self.assertIsNone(room_snapshot(self.observation, (2, 10), 100))
        self.row['kind'] = '4A'
        self.observation['services'].append(self.row)
        self.assertIsNone(room_snapshot(self.observation, (2, 10), 100))

    def test_missing_values_and_modes(self):
        self.row['values']['temperature'] = None
        self.assertIsNone(room_snapshot(self.observation, (2, 10), 100))
        self.row['values']['temperature'] = 19
        self.row['values']['target_state'] = 2
        self.assertIsNone(room_snapshot(self.observation, (2, 10), 100))
        self.row['values']['target_state'] = 0
        self.row['values']['heating_state'] = 0
        snapshot = room_snapshot(self.observation, (2, 10), 100)
        self.assertEqual(snapshot['mode'], 'off')
        self.assertIs(snapshot['heating'], False)
        self.row['values'].pop('heating_state')
        self.assertIsNone(room_snapshot(self.observation, (2, 10), 100)['heating'])

    async def test_preview_delegation_preserves_priorities_and_unknown(self):
        runtime = PreviewRuntime(AsyncMock())
        runtime.update = AsyncMock(return_value=('preview', 'heat', 21))
        now = datetime.fromtimestamp(100, timezone.utc)
        self.assertEqual(await runtime.update_local(now, self.observation, (2, 10),
                         True, away=True, vacation=True, boost=True), ('preview', 'heat', 21))
        runtime.update.assert_awaited_once_with(now, room_snapshot(self.observation, (2, 10), 100),
                                                 True, away=True, vacation=True, boost=True)
        await runtime.update_local(now, None, (2, 10))
        runtime.update.assert_awaited_with(now, None, False, away=False, vacation=False, boost=False)

    def test_available_room_services(self):
        valid = {'aid': 2, 'iid': 10, 'kind': '4A',
                 'fields': {'temperature': (2, 11), 'target_state': (2, 12)}}
        other = dict(valid, iid=20)
        ambiguous = dict(valid, iid=30)
        battery = dict(valid, iid=40, kind='96')
        incomplete = dict(valid, iid=50, fields={'temperature': (2, 51)})
        inventory = [valid, other, ambiguous, ambiguous, battery, incomplete]
        self.assertEqual(available_room_services(inventory, {(2, 20)}), {(2, 10): valid})
        self.assertEqual(available_room_services([], set()), {})
        self.assertEqual(available_room_services([valid], {(2, 10)}), {})

    async def test_wizard_inventory_probe(self):
        connection = AsyncMock()
        connection.connect.return_value = [{'aid': 2, 'services': [
            {'iid': 10, 'type': '4A', 'characteristics': [
                {'iid': 11, 'type': '11', 'perms': ['pr']},
                {'iid': 12, 'type': '33', 'perms': ['pr']}]}
        ]}]
        credentials = {'Connection': 'IP'}
        result = await inspect_room_services(connection, 'bridge', credentials, set())
        self.assertEqual(set(result), {(2, 10)})
        connection.connect.assert_awaited_once_with('bridge', credentials)
        connection.close.assert_awaited_once()
        connection.read.assert_not_awaited()
        self.assertEqual(await inspect_room_services(connection, 'bridge', credentials, {(2, 10)}), {})
        self.assertEqual(connection.close.await_count, 2)

    async def test_wizard_probe_failure_cleanup(self):
        connection = AsyncMock()
        connection.connect.side_effect = OSError('offline')
        with self.assertRaises(OSError):
            await inspect_room_services(connection, 'bridge', {}, set())
        connection.close.assert_awaited_once()
        connection.connect.side_effect = None
        connection.connect.return_value = [{}]
        with self.assertRaises(KeyError):
            await inspect_room_services(connection, 'bridge', {}, set())
        self.assertEqual(connection.close.await_count, 2)

    def test_wizard_selection_rechecks_assignments(self):
        selection = RoomSelection('bridge-a', {(2, 10): {'name': 'Room A'}, (2, 20): {'name': None}})
        self.assertEqual(selection.choices(set()), {'2:10': 'Room A', '2:20': 'Thermostat 2:20'})
        self.assertEqual(selection.select('2:10', set()), {'bridge_id': 'bridge-a', 'aid': 2, 'iid': 10})
        self.assertEqual(selection.choices({(2, 10)}), {'2:20': 'Thermostat 2:20'})
        for key in ('2:10', '2:99', 'invalid'):
            with self.assertRaises(ValueError):
                selection.select(key, {(2, 10)})
        self.assertEqual(selection.choices({(2, 10), (2, 20)}), {})


    async def test_direct_runtime_freshness_and_recovery(self):
        poller = AsyncMock()
        now = [100]
        runtime = DirectRoomRuntime(poller, (2, 10), lambda: now[0])
        self.assertIsNone(runtime.snapshot)
        poller.poll.return_value = self.observation
        self.assertEqual(await runtime.refresh(), room_snapshot(self.observation, (2, 10), 100))
        now[0] = 221
        self.assertIsNone(runtime.snapshot)
        now[0] = 100
        poller.poll.return_value = None
        self.assertIsNone(await runtime.refresh())
        poller.poll.return_value = self.observation
        await runtime.refresh()
        poller.poll.side_effect = OSError('offline')
        with self.assertRaises(OSError):
            await runtime.refresh()
        self.assertIsNone(runtime.snapshot)
        poller.poll.side_effect = None
        await runtime.refresh()
        await runtime.close()
        self.assertIsNone(runtime.snapshot)
        poller.close.assert_awaited_once()


    async def test_restore_direct_room_from_private_store(self):
        bridge_id = 'aa:bb:cc:dd:ee:01'
        mapping = {'bridge_id': bridge_id.upper(), 'aid': 2, 'iid': 10}
        self.assertEqual(direct_room_identity(mapping), (bridge_id, (2, 10)))
        for key, values in {'bridge_id': [None, 'invalid'], 'aid': [True, 0],
                            'iid': [False, 0]}.items():
            for value in values:
                with self.assertRaises(ValueError):
                    direct_room_identity(dict(mapping, **{key: value}))
        store = AsyncMock()
        connection = AsyncMock()
        factory = Mock(return_value=connection)
        store.load.return_value = None
        with self.assertRaises(ValueError):
            await load_direct_room(mapping, store, factory, lambda: 100)
        factory.assert_not_called()
        credentials = dict(Connection="IP", AccessoryPairingID=bridge_id,
                           AccessoryLTPK="ab"*32, iOSDeviceLTSK="cd"*32,
                           iOSDeviceLTPK="ef"*32, iOSPairingId="synthetic",
                           AccessoryIP="192.168.1.20", AccessoryPort=12345)
        store.load.return_value = credentials
        runtime = await load_direct_room(mapping, store, factory, lambda: 100)
        factory.assert_called_once_with()
        self.assertIsNone(runtime.snapshot)
        connection.connect.return_value = []
        self.assertIsNone(await runtime.refresh())
        connection.connect.assert_awaited_once_with(bridge_id, credentials)
        await runtime.close()
        connection.close.assert_awaited_once()


    async def test_shared_bridge_runtime_lifecycle(self):
        poller = AsyncMock()
        now = [100]
        runtime = SharedBridgeRuntime(poller, lambda: now[0])
        await runtime.refresh()
        poller.poll.assert_not_awaited()
        first, second = (2, 10), (2, 20)
        await runtime.attach(first)
        await runtime.attach(second)
        with self.assertRaises(ValueError):
            await runtime.attach(first)
        poller.poll.return_value = {'observed_at': 100, 'services': [
            self.row, dict(self.row, iid=20, values=dict(self.row['values'], temperature=18))]}
        await runtime.refresh()
        poller.poll.assert_awaited_once()
        self.assertEqual(runtime.snapshot(first)['temperature'], 19.5)
        self.assertEqual(runtime.snapshot(second)['temperature'], 18)
        now[0] = 221
        self.assertIsNone(runtime.snapshot(first))
        now[0] = 100
        poller.poll.side_effect = OSError('offline')
        with self.assertRaises(OSError):
            await runtime.refresh()
        self.assertIsNone(runtime.snapshot(first))
        self.assertIsNone(runtime.snapshot(second))
        await runtime.detach(first)
        poller.close.assert_not_awaited()
        self.assertIsNone(runtime.snapshot(first))
        with self.assertRaises(ValueError):
            await runtime.detach(first)
        await runtime.detach(second)
        poller.close.assert_awaited_once()
        await runtime.refresh()
        self.assertEqual(poller.poll.await_count, 2)
        with self.assertRaises(ValueError):
            await runtime.attach(first)

    async def test_bridge_registry_sharing_and_recreation(self):
        import asyncio
        factory = AsyncMock(side_effect=lambda bridge: SharedBridgeRuntime(AsyncMock(), lambda: 100))
        registry = BridgeRuntimeRegistry(factory)
        first = {'bridge_id': 'aa:bb:cc:dd:ee:01', 'aid': 2, 'iid': 10}
        second = dict(first, bridge_id=first['bridge_id'].upper(), iid=20)
        third = dict(first, bridge_id='aa:bb:cc:dd:ee:02')
        one, two = await asyncio.gather(registry.attach(first), registry.attach(second))
        self.assertIs(one, two)
        factory.assert_awaited_once_with(first['bridge_id'])
        with self.assertRaises(ValueError):
            await registry.attach(first)
        other = await registry.attach(third)
        self.assertIsNot(one, other)
        await registry.detach(first)
        with self.assertRaises(ValueError):
            await registry.detach(first)
        one._poller.close.assert_not_awaited()
        await registry.detach(second)
        one._poller.close.assert_awaited_once()
        await registry.detach(third)
        other._poller.close.assert_awaited_once()
        restored = await registry.attach(first)
        self.assertIsNot(one, restored)
        await registry.detach(first)


    async def test_shared_bridge_restore_and_close_failure(self):
        bridge_id = 'aa:bb:cc:dd:ee:01'
        mapping = {'bridge_id': bridge_id, 'aid': 2, 'iid': 10}
        store = AsyncMock()
        connection = AsyncMock()
        factory = Mock(return_value=connection)
        store.load.return_value = None
        with self.assertRaises(ValueError):
            await load_shared_bridge(bridge_id, store, factory, lambda: 100)
        factory.assert_not_called()
        store.load.return_value = dict(Connection="IP", AccessoryPairingID=bridge_id,
                           AccessoryLTPK="ab"*32, iOSDeviceLTSK="cd"*32,
                           iOSDeviceLTPK="ef"*32, iOSPairingId="synthetic",
                           AccessoryIP="192.168.1.20", AccessoryPort=12345)
        async def restore(bridge):
            return await load_shared_bridge(bridge, store, factory, lambda: 100)
        registry = BridgeRuntimeRegistry(restore)
        runtime = await registry.attach(mapping)
        connection.connect.return_value = []
        await runtime.refresh()
        self.assertIsNone(runtime.snapshot((2, 10)))
        connection.close.side_effect = OSError('close failed')
        with self.assertRaises(OSError):
            await registry.detach(mapping)
        connection.close.side_effect = None
        restored = await registry.attach(mapping)
        self.assertIsNot(runtime, restored)
        await registry.detach(mapping)


    async def test_registry_refresh_isolates_bridge_failures(self):
        pollers = {}
        async def create(bridge):
            poller = pollers[bridge] = AsyncMock()
            poller.poll.return_value = self.observation
            return SharedBridgeRuntime(poller, lambda: 100)
        registry = BridgeRuntimeRegistry(create)
        self.assertEqual(await registry.refresh_all(), [])
        first = {'bridge_id': 'aa:bb:cc:dd:ee:01', 'aid': 2, 'iid': 10}
        second = dict(first, iid=20)
        third = dict(first, bridge_id='aa:bb:cc:dd:ee:02')
        runtime = await registry.attach(first)
        self.assertIs(await registry.attach(second), runtime)
        other = await registry.attach(third)
        pollers[third['bridge_id']].poll.side_effect = OSError('offline')
        results = await registry.refresh_all()
        self.assertIsNone(results[0])
        self.assertIsInstance(results[1], OSError)
        self.assertEqual(runtime.snapshot((2, 10))['temperature'], 19.5)
        self.assertIsNone(other.snapshot((2, 10)))
        pollers[first['bridge_id']].poll.assert_awaited_once()
        pollers[third['bridge_id']].poll.assert_awaited_once()
        await registry.detach(first)
        await registry.detach(second)
        await registry.detach(third)
        self.assertEqual(await registry.refresh_all(), [])
