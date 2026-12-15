"""Explicit authorization boundary for imported HomeKit IP pairing data.

No implicit import from other integrations; no pairing or persistence.
"""
import re
from ipaddress import ip_address

_ID = re.compile(r"[0-9a-f]{2}(?::[0-9a-f]{2}){5}", re.I)
_KEY = re.compile(r"[0-9a-f]{64}", re.I)


def authorized_pairing(bridge_id, credentials, *, confirmed=False):
    """Validate an explicitly supplied pairing, returning only permitted fields.

    Confirmation is a caller-provided user decision, not proof of authenticity.
    The read-only session must still verify the accessory cryptographically.
    """
    if confirmed is not True:
        raise ValueError("Explicit authorization required")
    if not isinstance(bridge_id, str) or not _ID.fullmatch(bridge_id):
        raise ValueError("Invalid bridge identity")
    if not isinstance(credentials, dict) or credentials.get("Connection") != "IP":
        raise ValueError("IP pairing required")
    identity = credentials.get("AccessoryPairingID")
    if not isinstance(identity, str) or identity.casefold() != bridge_id.casefold():
        raise ValueError("Pairing identity mismatch")
    result = {"Connection": "IP", "AccessoryPairingID": identity}
    for field in ("AccessoryLTPK", "iOSDeviceLTSK", "iOSDeviceLTPK"):
        value = credentials.get(field)
        if not isinstance(value, str) or not _KEY.fullmatch(value):
            raise ValueError("Invalid pairing key")
        result[field] = value
    client = credentials.get("iOSPairingId")
    if not isinstance(client, str) or not client.strip():
        raise ValueError("Invalid controller identity")
    result["iOSPairingId"] = client
    port = credentials.get("AccessoryPort")
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Invalid pairing port")
    address = credentials.get("AccessoryIP")
    if not isinstance(address, str):
        raise ValueError("Invalid pairing address")
    try:
        ip = ip_address(address)
    except ValueError:
        raise ValueError("Invalid pairing address") from None
    if ip.is_unspecified or ip.is_multicast or ip.is_loopback or ip.is_global:
        raise ValueError("Local unicast pairing address required")
    result.update(AccessoryIP=str(ip), AccessoryPort=port)
    return result
