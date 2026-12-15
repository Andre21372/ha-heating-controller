import pytest
pytest_plugins = ["pytest_homeassistant"]
@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture(autouse=True)
def isolate_zeroconf_dependency():
    """Keep HA integration tests socket-free; real discovery runs in separate CI jobs."""
    from unittest.mock import patch, AsyncMock
    with patch('homeassistant.components.zeroconf.async_setup', new=AsyncMock(return_value=True)):
        yield
