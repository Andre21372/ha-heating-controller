"""Synthetic HA timer lifecycle; no physical network."""
from datetime import timedelta
from unittest.mock import AsyncMock, Mock, patch

import pytest

from custom_components.advanced_tado.bridge_service import BridgePollingService


@pytest.mark.asyncio
async def test_bridge_timer_lifecycle(hass, caplog):
    registry = AsyncMock()
    registry.refresh_all.return_value = [None, OSError("private detail")]
    service = BridgePollingService(hass, registry)
    unsubscribe = Mock()
    with patch("custom_components.advanced_tado.bridge_service.async_track_time_interval",
               return_value=unsubscribe) as schedule:
        await service.refresh()
        registry.refresh_all.assert_not_awaited()
        service.start()
        service.start()
        schedule.assert_called_once_with(hass, service.refresh, timedelta(seconds=30))
        await service.refresh()
        registry.refresh_all.assert_awaited_once()
        assert "Direct bridge observation failed" in caplog.text
        assert "private detail" not in caplog.text
        await service.stop()
        await service.stop()
        unsubscribe.assert_called_once()
        await service.refresh()
        registry.refresh_all.assert_awaited_once()
        service.start()
        assert schedule.call_count == 2
        await service.stop()
