"""Real HA config flow with mocked discovery; no network or pairing."""
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import data_entry_flow

DOMAIN = "advanced_tado"
IDENTITY = "aa:bb:cc:dd:ee:01"


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome", ["selected", "invalid", "empty", "error"])
async def test_direct_discovery_preview(hass, outcome):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] is data_entry_flow.FlowResultType.MENU
    assert "direct_discovery" in result["menu_options"]
    flow_id = result["flow_id"]
    result = await hass.config_entries.flow.async_configure(
        flow_id, {"next_step_id": "direct_discovery"})
    assert result["step_id"] == "direct_discovery"
    instance = object()
    candidates = {} if outcome == "empty" else {
        IDENTITY: {"id": IDENTITY, "name": "Synthetic Tado", "model": "Tado"}}
    with patch("homeassistant.components.zeroconf.async_get_async_instance",
               new=AsyncMock(return_value=instance)), patch(
        "custom_components.advanced_tado.config_flow.scan_local_bridges",
        new=AsyncMock(return_value=candidates,
                      side_effect=OSError("offline") if outcome == "error" else None)) as scan:
        result = await hass.config_entries.flow.async_configure(flow_id, {})
        scan.assert_awaited_once_with(instance)
    if outcome in ("empty", "error"):
        assert result["type"] is data_entry_flow.FlowResultType.ABORT
        assert result["reason"] == ("direct_no_bridges" if outcome == "empty" else "direct_discovery_failed")
    else:
        assert result["step_id"] == "direct_bridge"
        if outcome == "invalid":
            # Bypass HA schema validation to exercise the defensive flow guard.
            flow = hass.config_entries.flow._progress[flow_id]
            result = await flow.async_step_direct_bridge({"bridge": "forged"})
            assert result["reason"] == "direct_invalid_bridge"
            hass.config_entries.flow.async_abort(flow_id)
        else:
            result = await hass.config_entries.flow.async_configure(flow_id, {"bridge": IDENTITY})
            assert result["step_id"] == "direct_authorize"
            hass.config_entries.flow.async_abort(flow_id)
    assert not hass.config_entries.async_entries(DOMAIN)


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome", ["selected", "denied", "malformed", "error", "empty", "forged", "assigned", "stale"])
async def test_direct_authorization_preview(hass, outcome):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    flow_id = result["flow_id"]
    await hass.config_entries.flow.async_configure(flow_id, {"next_step_id": "direct_discovery"})
    instance = object()
    candidates = {IDENTITY: {"id": IDENTITY, "name": "Synthetic Tado", "model": "Tado"}}
    credentials = dict(Connection="IP", AccessoryPairingID=IDENTITY,
                       AccessoryLTPK="ab"*32, iOSDeviceLTSK="cd"*32,
                       iOSDeviceLTPK="ef"*32, iOSPairingId="synthetic",
                       AccessoryIP="192.168.1.20", AccessoryPort=12345)
    services = {} if outcome == "empty" else {(2, 3): {"name": "Synthetic thermostat"}}
    flow = hass.config_entries.flow._progress[flow_id]
    entries = []
    with patch("homeassistant.components.zeroconf.async_get_async_instance",
               new=AsyncMock(return_value=instance)), patch(
        "custom_components.advanced_tado.config_flow.scan_local_bridges",
        new=AsyncMock(return_value=candidates)), patch(
        "custom_components.advanced_tado.config_flow.verify_local_bridge",
        new=AsyncMock(return_value=services,
                      side_effect=OSError("offline") if outcome == "error" else None)) as verify, patch.object(
        flow, "_async_current_entries", side_effect=lambda: entries):
        await hass.config_entries.flow.async_configure(flow_id, {})
        result = await hass.config_entries.flow.async_configure(flow_id, {"bridge": IDENTITY})
        assert result["step_id"] == "direct_authorize"
        if outcome == "assigned":
            entries.append(SimpleNamespace(data={"bridge_id": IDENTITY, "aid": 2, "iid": 3}))
        else:
            entries.extend([SimpleNamespace(data={}),
                            SimpleNamespace(data={"bridge_id": IDENTITY}),
                            SimpleNamespace(data={"bridge_id": IDENTITY, "aid": 2})])
        result = await hass.config_entries.flow.async_configure(flow_id, {
            "pairing": "not-json" if outcome == "malformed" else json.dumps(credentials),
            "confirmed": outcome != "denied",
        })
        if outcome in ("denied", "malformed"):
            assert result["reason"] == "direct_invalid_pairing"
            verify.assert_not_awaited()
        else:
            verify.assert_awaited_once_with(instance, IDENTITY, credentials, confirmed=True)
            if outcome == "error":
                assert result["reason"] == "direct_verification_failed"
            elif outcome in ("empty", "assigned"):
                assert result["reason"] == "direct_no_thermostats"
            else:
                assert result["step_id"] == "direct_thermostat"
                assert not hasattr(flow, "direct_credentials")
                if outcome in ("forged", "stale"):
                    if outcome == "stale":
                        entries.append(SimpleNamespace(data={"bridge_id": IDENTITY, "aid": 2, "iid": 3}))
                    result = await flow.async_step_direct_thermostat(
                        {"thermostat": "2:3" if outcome == "stale" else "9:9"})
                    assert result["reason"] == "direct_invalid_thermostat"
                    hass.config_entries.flow.async_abort(flow_id)
                else:
                    result = await hass.config_entries.flow.async_configure(flow_id, {"thermostat": "2:3"})
                    assert result["reason"] == "direct_preview_complete"
    assert not hass.config_entries.async_entries(DOMAIN)


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome", ["new", "reuse", "conflict", "denied", "error", "stale"])
async def test_direct_persistent_consent(hass, outcome):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    flow_id = result["flow_id"]
    flow = hass.config_entries.flow._progress[flow_id]
    credentials = dict(Connection="IP", AccessoryPairingID=IDENTITY,
                       AccessoryLTPK="ab"*32, iOSDeviceLTSK="cd"*32,
                       iOSDeviceLTPK="ef"*32, iOSPairingId="synthetic",
                       AccessoryIP="192.168.1.20", AccessoryPort=12345)
    candidates = {IDENTITY: {"id": IDENTITY, "name": "Synthetic Tado", "model": "Tado"}}
    store = AsyncMock()
    store.load.return_value = (credentials if outcome == "reuse" else
                               dict(credentials, iOSPairingId="other") if outcome == "conflict" else None)
    if outcome == "error":
        store.save.side_effect = OSError("private detail")
    entries = []
    with patch("homeassistant.components.zeroconf.async_get_async_instance", new=AsyncMock(return_value=object())), patch(
        "custom_components.advanced_tado.config_flow.scan_local_bridges", new=AsyncMock(return_value=candidates)), patch(
        "custom_components.advanced_tado.config_flow.verify_local_bridge", new=AsyncMock(return_value={(2, 3): {"name": "Synthetic"}})), patch(
        "custom_components.advanced_tado.config_flow.private_pairing_store", return_value=store), patch.object(
        flow, "_async_current_entries", side_effect=lambda: entries):
        result = await flow.async_step_direct_add()
        assert result["step_id"] == "direct_discovery"
        await flow.async_step_direct_discovery({})
        await flow.async_step_direct_bridge({"bridge": IDENTITY})
        await flow.async_step_direct_authorize({"pairing": json.dumps(credentials), "confirmed": True})
        result = await flow.async_step_direct_thermostat({"thermostat": "2:3"})
        assert result["step_id"] == "direct_confirm"
        store.save.assert_not_awaited()
        if outcome == "stale":
            entries.append(SimpleNamespace(data={"bridge_id": IDENTITY, "aid": 2, "iid": 3}))
        result = await flow.async_step_direct_confirm({"name": "Synthetic room", "save_pairing": outcome != "denied"})
        assert not hasattr(flow, "_direct_pending_pairing")
        if outcome in ("new", "reuse"):
            assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
            assert result["data"] == {"kind": "direct_room", "bridge_id": IDENTITY, "aid": 2, "iid": 3}
        else:
            assert result["reason"] == {"conflict": "direct_pairing_conflict", "denied": "direct_storage_denied",
                "error": "direct_storage_failed", "stale": "direct_invalid_thermostat"}[outcome]
        if outcome in ("new", "error"):
            store.save.assert_awaited_once_with(credentials, confirmed=True)
        else:
            store.save.assert_not_awaited()
    hass.config_entries.flow.async_abort(flow_id)
