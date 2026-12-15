"""Read-only discovery of candidate Tado HomeKit IP bridges.

Advertisements are untrusted hints, not proof of manufacturer or authorization.
The caller owns the controller and its Zeroconf browser lifecycle.
"""
import asyncio
import re

_BRIDGE_ID = re.compile(r"[0-9a-f]{2}(?::[0-9a-f]{2}){5}")


async def discover_bridge_candidates(controller):
    """Return candidate identities without pairing, writing or storing secrets."""
    candidates = {}
    async for discovery in controller.async_discover():
        description = discovery.description
        identity = description.id.lower()
        if not _BRIDGE_ID.fullmatch(identity):
            continue
        if description.type != "_hap._tcp.local.":
            continue
        if not any("tado" in value.casefold()
                   for value in (description.name, description.model)):
            continue
        candidates[identity] = {
            "id": identity,
            "name": description.name,
            "model": description.model,
        }
    return candidates


async def scan_local_bridges(zeroconf_instance, *, timeout=10, settle=2):
    """Own a temporary HAP browser and IP controller, not the shared Zeroconf.

    Use an isolated browser on the caller's AsyncZeroconf instance. Results
    remain unauthenticated hints; no pairing or credential access occurs.
    """
    from zeroconf.asyncio import AsyncServiceBrowser
    from .direct import ip_controller_factory

    browser = AsyncServiceBrowser(
        zeroconf_instance.zeroconf, "_hap._tcp.local.",
        handlers=[_ignore_service_event])
    try:
        controller = ip_controller_factory(zeroconf_instance)()
        try:
            await asyncio.wait_for(controller.async_start(), timeout)
            await asyncio.sleep(settle)
            return await asyncio.wait_for(discover_bridge_candidates(controller), timeout)
        finally:
            await controller.async_stop()
    finally:
        await browser.async_cancel()


def _ignore_service_event(zeroconf, service_type, name, state_change):
    """Keep the browser alive; aiohomekit handles discovery events."""
    return None


async def verify_local_bridge(zeroconf_instance, bridge_id, credentials, *, confirmed=False):
    """Probe an explicitly authorized pairing while a temporary HAP browser is alive.

    Return only eligible thermostat metadata. Never persist or unpair.
    """
    from zeroconf.asyncio import AsyncServiceBrowser
    from .authorization import authorized_pairing
    from .direct import DirectTadoConnection, ip_controller_factory
    from .room_source import inspect_room_services

    data = authorized_pairing(bridge_id, credentials, confirmed=confirmed)
    browser = AsyncServiceBrowser(
        zeroconf_instance.zeroconf, "_hap._tcp.local.",
        handlers=[_ignore_service_event])
    try:
        connection = DirectTadoConnection(ip_controller_factory(zeroconf_instance))
        return await inspect_room_services(connection, bridge_id.lower(), data, set())
    finally:
        await browser.async_cancel()
