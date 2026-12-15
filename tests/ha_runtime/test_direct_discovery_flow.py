"""Real HA config flow with mocked discovery; no network or pairing."""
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
            assert result["reason"] == "direct_preview_complete"
    assert not hass.config_entries.async_entries(DOMAIN)
