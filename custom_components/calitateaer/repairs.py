"""Repair flows for CalitateAer."""
from __future__ import annotations

import voluptuous as vol
from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant

from .const import CONF_POIS
from .zones import ISSUE_PREFIX, sync_zone_pois


class AddZoneFlow(RepairsFlow):
    """Add a newly created zone as a monitored point."""

    def __init__(self, data: dict) -> None:
        """Remember which entry and zone the repair is about."""
        self._entry_id = data["entry_id"]
        self._zone = data["zone"]

    async def async_step_init(self, user_input=None):
        """Show the confirmation."""
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input=None):
        """Add the zone and reload the entry."""
        if user_input is not None:
            entry = self.hass.config_entries.async_get_entry(self._entry_id)
            if entry is not None:
                options = dict(entry.options)
                pois = list(options.get(CONF_POIS, entry.data.get(CONF_POIS)) or [])
                selected = [poi["zone"] for poi in pois if poi.get("source") == "zone"] + [self._zone]
                options[CONF_POIS] = sync_zone_pois(self.hass, pois, selected)
                self.hass.config_entries.async_update_entry(entry, options=options)
            return self.async_create_entry(data={})
        return self.async_show_form(step_id="confirm", data_schema=vol.Schema({}))


async def async_create_fix_flow(hass: HomeAssistant, issue_id: str, data: dict | None) -> RepairsFlow:
    """Create the flow that fixes one issue."""
    if issue_id.startswith(ISSUE_PREFIX) and data:
        return AddZoneFlow(data)
    raise ValueError(f"Unknown repair {issue_id}")
