"""R160: a standalone integration must not be listed as a helper."""
from homeassistant.loader import async_get_config_flows


async def test_r160_configuration_list_classification(hass):
    domain = "advanced_tado"
    assert domain in await async_get_config_flows(hass)
    assert domain in await async_get_config_flows(hass, "hub")
    assert domain not in await async_get_config_flows(hass, "helper")
