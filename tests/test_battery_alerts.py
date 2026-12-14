"""P20: alert episodes persist and unknown data cannot rearm them."""
import pathlib
import sys
import types
import unittest
from unittest.mock import AsyncMock
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.battery_alerts import BatteryAlerts, mobile_services

class BatteryAlertAcceptance(unittest.IsolatedAsyncioTestCase):
    async def test_p20_04_episode_reload_recovery(self):
        store=types.SimpleNamespace(async_load=AsyncMock(return_value=None),async_save=AsyncMock())
        alerts=BatteryAlerts(store)
        await alerts.load()
        deliver=AsyncMock()
        async def update(value):
            await alerts.update([{'entity_id':'a','percentage':value}],10,deliver)
        await update(10)
        await update(None)
        await update(9)
        self.assertEqual(deliver.await_count,1)
        store.async_load.return_value=['a']
        alerts=BatteryAlerts(store)
        await alerts.load()
        await update(5)
        self.assertEqual(deliver.await_count,1)
        await update(90)
        await update(80)
        await update(10)
        self.assertEqual(deliver.await_count,2)
        self.assertEqual([c.args[0] for c in store.async_save.await_args_list],[['a'],[],['a']])
    async def test_p20_05_delivery_failure_and_invalid_storage(self):
        store=types.SimpleNamespace(async_load=AsyncMock(return_value={}),async_save=AsyncMock())
        alerts=BatteryAlerts(store)
        with self.assertRaises(ValueError):
            await alerts.load()
        store.async_load.return_value=[1]
        with self.assertRaises(ValueError):
            await alerts.load()
        deliver=AsyncMock(side_effect=OSError('outage'))
        with self.assertRaises(OSError):
            await alerts.update([{'entity_id':'a','percentage':1}],10,deliver)
        self.assertEqual(alerts.sent,set())
        store.async_save.assert_not_awaited()

    def test_p20_11_mobile_service_allowlist(self):
        self.assertEqual(mobile_services(['mobile_app_b','email','mobile_app_a','notify']),['mobile_app_a','mobile_app_b'])


    async def test_p20_14_stable_identity_and_legacy_migration(self):
        store=types.SimpleNamespace(async_load=AsyncMock(return_value=['sensor.old']),async_save=AsyncMock())
        alerts=BatteryAlerts(store)
        await alerts.load()
        deliver=AsyncMock()
        async def update(entity,value):
            await alerts.update([{'entity_id':entity,'alert_key':'stable-id','percentage':value}],10,deliver)
        await update('sensor.old',None)
        self.assertEqual(alerts.sent,{'stable-id'})
        store.async_save.assert_awaited_once_with(['stable-id'])
        await update('sensor.new',9)
        deliver.assert_not_awaited()
        store.async_load.return_value=['stable-id']
        alerts=BatteryAlerts(store)
        await alerts.load()
        await update('sensor.new',10)
        deliver.assert_not_awaited()
        await update('sensor.new',80)
        await update('sensor.new',10)
        deliver.assert_awaited_once()
