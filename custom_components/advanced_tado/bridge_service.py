"""HA-owned polling timer for passive direct bridge runtimes.

The registry owns connections; the timer never creates a room or writes to hardware.
"""
import asyncio
from datetime import timedelta
import logging
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.dispatcher import async_dispatcher_send

BRIDGE_UPDATED = 'advanced_tado_direct_bridge_updated'

_LOGGER = logging.getLogger(__name__)


class BridgePollingService:
    def __init__(self, hass, registry):
        self._hass = hass
        self._registry = registry
        self._unsubscribe = None
        self._lock = asyncio.Lock()

    def start(self):
        if self._unsubscribe is None:
            self._unsubscribe = async_track_time_interval(
                self._hass, self.refresh, timedelta(seconds=30))

    async def refresh(self, now=None):
        async with self._lock:
            if self._unsubscribe is None:
                return
            results = await self._registry.refresh_all()
            for result in results:
                if isinstance(result, BaseException):
                    # Exception messages may contain pairing data or addresses.
                    _LOGGER.warning("Direct bridge observation failed; will retry")
            async_dispatcher_send(self._hass, BRIDGE_UPDATED)

    async def stop(self):
        async with self._lock:
            if self._unsubscribe is not None:
                self._unsubscribe()
                self._unsubscribe = None
