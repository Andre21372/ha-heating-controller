"""Read-only discovery of candidate Tado HomeKit IP bridges.

Advertisements are untrusted hints, not proof of manufacturer or authorization.
The caller owns the controller and its Zeroconf browser lifecycle.
"""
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
