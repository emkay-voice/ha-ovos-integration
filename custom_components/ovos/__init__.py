"""The OpenVoiceOS integration: any OpenVoiceOS as a device in Home Assistant.

Two kinds of config entries share the `ovos` domain (see const.py): the one
"OpenVoiceOS devices" entry that lets devices connect to Home Assistant, and
one entry per OpenVoiceOS device (device/).
"""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError

from .const import (
    CONF_ENTRY_TYPE,
    DATA_DEVICES,
    DATA_INBOUND_HUB,
    DOMAIN,
    ENTRY_TYPE_DEVICE,
    ENTRY_TYPE_INBOUND,
)
from .device import (
    async_remove_device_entry,
    async_setup_device_entry,
    async_unload_device_entry,
)
from .device.inbound import async_setup_inbound
from .services import async_setup_services


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    hass.data.setdefault(DOMAIN, {}).setdefault(DATA_DEVICES, {})
    async_setup_inbound(hass)
    async_setup_services(hass)
    return True


def _entry_type(entry: ConfigEntry) -> str | None:
    return entry.data.get(CONF_ENTRY_TYPE)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if _entry_type(entry) == ENTRY_TYPE_DEVICE:
        return await async_setup_device_entry(hass, entry)
    if _entry_type(entry) == ENTRY_TYPE_INBOUND:
        hass.data[DOMAIN][DATA_INBOUND_HUB].enabled = True
        return True
    # an entry for the haos-ovos-addons, from before 0.9.0
    raise ConfigEntryError(
        "The haos-ovos-addons part was taken out of this integration in 0.9.0 "
        "(the last version with it is 0.8.0). Delete this entry."
    )


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if _entry_type(entry) == ENTRY_TYPE_DEVICE:
        return await async_unload_device_entry(hass, entry)
    if _entry_type(entry) == ENTRY_TYPE_INBOUND:
        hass.data[DOMAIN][DATA_INBOUND_HUB].enabled = False
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    if _entry_type(entry) == ENTRY_TYPE_DEVICE:
        await async_remove_device_entry(hass, entry)
