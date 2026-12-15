"""Exercise installed aiohomekit APIs on isolated loopback without real pairing."""
import asyncio
import importlib.metadata
import pathlib
import sys
import types

ROOT=pathlib.Path(__file__).resolve().parents[1]
package=types.ModuleType('advanced_tado')
package.__path__=[str(ROOT/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.tado.direct import ip_controller_factory
from advanced_tado.tado.discovery import discover_bridge_candidates, _ignore_service_event
from zeroconf.asyncio import AsyncZeroconf, AsyncServiceBrowser
from zeroconf import IPVersion

async def main():
    zc=AsyncZeroconf(interfaces=['127.0.0.1'],ip_version=IPVersion.V4Only)
    browser=AsyncServiceBrowser(zc.zeroconf,'_hap._tcp.local.',handlers=[_ignore_service_event])
    try:
        controller=ip_controller_factory(zc)()
        try:
            await asyncio.wait_for(controller.async_start(),10)
            candidates=await asyncio.wait_for(discover_bridge_candidates(controller),10)
            assert candidates=={}, 'Loopback unexpectedly contains a candidate'
            assert callable(controller.load_pairing)
        finally:
            await asyncio.wait_for(controller.async_stop(),10)
    finally:
        try:
            await browser.async_cancel()
        finally:
            await zc.async_close()
    print('aiohomekit',importlib.metadata.version('aiohomekit'),'real IP controller lifecycle PASS')

if __name__=='__main__':
    asyncio.run(main())
