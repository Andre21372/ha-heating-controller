"""Verify the standalone integration appears in the actual HA add dialog data."""
from homeassistant.loader import async_get_config_flows
from homeassistant.setup import async_setup_component


async def test_r160_configuration_list_classification(hass, hass_ws_client):
    domain = "advanced_tado"
    assert domain in await async_get_config_flows(hass)
    assert domain not in await async_get_config_flows(hass, "helper")

    # The HA 2026.12 frontend's Add Integration dialog consumes this websocket
    # command, not a legacy flow_handlers?type=hub request.
    assert await async_setup_component(hass, "websocket_api", {})
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "integration/descriptions"})
    response = await client.receive_json()
    assert response["success"]
    custom = response["result"]["custom"]
    assert domain in custom["integration"]
    assert domain not in custom["helper"]
    assert custom["integration"][domain]["integration_type"] == "hub"
    assert custom["integration"][domain]["config_flow"] is True
