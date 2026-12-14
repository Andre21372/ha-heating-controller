"""Regression for P18: interval callbacks must never create observations."""
import pathlib
import sys
import types
import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock
from types import SimpleNamespace as NS
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.forecast_events import observe_forecast

class ForecastEventRegression(unittest.IsolatedAsyncioTestCase):
    async def test_p18_15_timer_and_manual_refresh_never_observe(self):
        observer=NS(update=AsyncMock())
        now=datetime(2026,12,14,12,tzinfo=timezone.utc)
        for event in (None,now):
            for eligible in (True,False):
                await observe_forecast(observer,event,'climate.synthetic',eligible=eligible)
        observer.update.assert_not_awaited()

    async def test_p18_16_actual_event_still_reaches_observer(self):
        observer=NS(update=AsyncMock())
        now=datetime(2026,12,14,12,tzinfo=timezone.utc)
        state=NS(state='heat',attributes={'current_temperature':18,'temperature':20,'hvac_action':'heating'})
        event=NS(data={'entity_id':'climate.synthetic','new_state':state},time_fired=now)
        await observe_forecast(observer,event,'climate.synthetic',eligible=True)
        observer.update.assert_awaited_once_with(now.timestamp(),
            {'temperature':18,'target':20,'mode':'heat','humidity':None},eligible=True,heating=True)

    async def test_weather_context_is_forwarded_only_with_source_observation(self):
        observer=NS(update=AsyncMock())
        now=datetime(2026,12,14,12,tzinfo=timezone.utc)
        state=NS(state='heat',attributes={'current_temperature':18,'temperature':20,'hvac_action':'heating'})
        event=NS(data={'entity_id':'climate.synthetic','new_state':state},time_fired=now)
        await observe_forecast(observer,event,'climate.synthetic',eligible=True,outdoor_temperature=0)
        observer.update.assert_awaited_once_with(now.timestamp(),
            {'temperature':18,'target':20,'mode':'heat','humidity':None,'outdoor_temperature':0},eligible=True,heating=True)
