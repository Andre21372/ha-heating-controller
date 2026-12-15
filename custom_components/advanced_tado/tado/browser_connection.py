"""Manage the lifetime of a HAP browser alongside a reconnectable IP session."""
from .discovery import _ignore_service_event
from .direct import DirectTadoConnection, ip_controller_factory


class BrowserConnection:
    def __init__(self, zeroconf_instance):
        self._zeroconf = zeroconf_instance
        self._browser = None
        self._connection = None

    async def connect(self, alias, credentials):
        from zeroconf.asyncio import AsyncServiceBrowser
        if self._browser is not None:
            raise RuntimeError("Bridge already connected")
        self._browser = AsyncServiceBrowser(
            self._zeroconf.zeroconf, "_hap._tcp.local.",
            handlers=[_ignore_service_event])
        try:
            self._connection = DirectTadoConnection(ip_controller_factory(self._zeroconf))
            return await self._connection.connect(alias, credentials)
        except BaseException:
            await self.close()
            raise

    async def read(self, addresses):
        if self._connection is None:
            raise RuntimeError("Bridge not connected")
        return await self._connection.read(addresses)

    async def close(self):
        connection, self._connection = self._connection, None
        browser, self._browser = self._browser, None
        try:
            if connection is not None:
                await connection.close()
        finally:
            if browser is not None:
                await browser.async_cancel()
