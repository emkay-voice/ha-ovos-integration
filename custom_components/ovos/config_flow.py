"""Config flow for OpenVoiceOS.

A device isn't added from here: it connects to Home Assistant itself (#9)
and is then offered under Discovered. What is added here is the permission
for devices to connect at all -- once.
"""
from __future__ import annotations

from homeassistant import config_entries

from .const import (
    CONF_DEVICE_ID,
    CONF_ENTRY_TYPE,
    CONF_MANUFACTURER,
    CONF_MODEL,
    CONF_NAME,
    CONF_SW_VERSION,
    CONF_TRANSPORT,
    CONF_USER_ID,
    CONF_VIA_DEVICE,
    DOMAIN,
    ENTRY_TYPE_DEVICE,
    ENTRY_TYPE_INBOUND,
    INBOUND_UNIQUE_ID,
    TRANSPORT_INBOUND,
)


class OvosConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """The "OpenVoiceOS devices" entry, and one entry per device."""

    VERSION = 2

    async def async_step_user(self, user_input=None):
        """Let OpenVoiceOS devices connect to this Home Assistant. HiveMind
        (#8) will be offered here too when it exists."""
        await self.async_set_unique_id(INBOUND_UNIQUE_ID)
        self._abort_if_unique_id_configured(error="device_connects_itself")
        if user_input is not None:
            return self.async_create_entry(
                title="OpenVoiceOS devices",
                data={CONF_ENTRY_TYPE: ENTRY_TYPE_INBOUND},
            )
        return self.async_show_form(step_id="user")

    async def async_step_integration_discovery(self, discovery_info):
        """A device connected over ovos/connect that HA doesn't know yet."""
        await self.async_set_unique_id(discovery_info[CONF_DEVICE_ID])
        self._abort_if_unique_id_configured()
        self._discovered = discovery_info
        self.context["title_placeholders"] = {"name": discovery_info[CONF_NAME]}
        if discovery_info.get(CONF_VIA_DEVICE):
            # a satellite its (accepted) hub paired: no second question (#12)
            return await self.async_step_discovery_confirm(user_input={})
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(self, user_input=None):
        info = self._discovered
        if user_input is not None:
            return self.async_create_entry(title=info[CONF_NAME], data={
                CONF_ENTRY_TYPE: ENTRY_TYPE_DEVICE,
                CONF_TRANSPORT: TRANSPORT_INBOUND,
                **{k: info.get(k) for k in (
                    CONF_DEVICE_ID, CONF_NAME, CONF_USER_ID,
                    CONF_MODEL, CONF_MANUFACTURER, CONF_SW_VERSION, CONF_VIA_DEVICE,
                ) if info.get(k) is not None},
            })
        return self.async_show_form(
            step_id="discovery_confirm",
            description_placeholders={
                "name": info[CONF_NAME],
                "model": info.get(CONF_MODEL) or "OpenVoiceOS",
                "user": info.get("user_name") or "?",
            },
        )
