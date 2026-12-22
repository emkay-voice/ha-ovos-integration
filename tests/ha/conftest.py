import pytest


@pytest.fixture(autouse=True)
def the_integration(enable_custom_integrations):
    """Home Assistant finds custom_components/ovos."""


@pytest.fixture(scope="session", autouse=True)
def mock_bluetooth_adapters():
    """Not needed here, and the plugin's own wants a certain version of habluetooth."""


@pytest.fixture(autouse=True)
def mock_bluetooth():
    """The same."""
