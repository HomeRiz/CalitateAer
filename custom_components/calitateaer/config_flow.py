"""Setup: RNMCA credentials, options, and saved locations (subentries)."""
from __future__ import annotations

from typing import Any
from uuid import uuid4

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    OptionsFlowWithReload,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .api import ApiError, AuthError, RnmcaApi
from .const import (
    CONF_PASSWORD,
    CONF_RADIUS,
    CONF_USERNAME,
    CONF_ADD_NEW,
    CONF_CLEAN_LIMIT,
    CONF_COLD_BELOW,
    CONF_HOT_ABOVE,
    CONF_TEMPERATURE_ENTITY,
    CONF_ENTITY_ID,
    CONF_LOCATIONS,
    CONF_PINS,
    CONF_LATITUDE,
    CONF_LOCATION,
    CONF_LONGITUDE,
    CONF_NAME,
    CONF_SHOW_PANEL,
    SUBENTRY_LOCATION,
    DEFAULT_CLEAN_LIMIT,
    DEFAULT_COLD_BELOW,
    DEFAULT_HOT_ABOVE,
    DEFAULT_RADIUS,
    DOMAIN,
    MAX_RADIUS,
    MAX_TEMPERATURE,
    MIN_RADIUS,
    MIN_TEMPERATURE,
    PLACE_DOMAINS,
    NAME,
)


def _radius_selector():
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=MIN_RADIUS, max=MAX_RADIUS, step=5, unit_of_measurement="km",
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def _temperature_selector():
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=MIN_TEMPERATURE, max=MAX_TEMPERATURE, step=1, unit_of_measurement="°C",
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def _entity_selector(multiple: bool = False):
    return selector.EntitySelector(selector.EntitySelectorConfig(domain=PLACE_DOMAINS, multiple=multiple))


def _coordinate_selector(limit: int):
    return selector.NumberSelector(
        selector.NumberSelectorConfig(min=-limit, max=limit, step="any", mode=selector.NumberSelectorMode.BOX)
    )


def _gps_schema(hass) -> vol.Schema:
    return vol.Schema({
        vol.Required(CONF_NAME): selector.TextSelector(),
        vol.Required(CONF_LATITUDE, default=round(hass.config.latitude, 5)): _coordinate_selector(90),
        vol.Required(CONF_LONGITUDE, default=round(hass.config.longitude, 5)): _coordinate_selector(180),
    })


def _map_schema(hass) -> vol.Schema:
    home = {CONF_LATITUDE: hass.config.latitude, CONF_LONGITUDE: hass.config.longitude}
    return vol.Schema({
        vol.Required(CONF_NAME): selector.TextSelector(),
        vol.Required(CONF_LOCATION, default=home): selector.LocationSelector(
            selector.LocationSelectorConfig(radius=False)
        ),
    })


def _pin(user_input: dict, from_map: bool) -> dict:
    """Name and coordinates from the GPS or the map step."""
    where = user_input[CONF_LOCATION] if from_map else user_input
    lat, lon = float(where[CONF_LATITUDE]), float(where[CONF_LONGITUDE])
    return {
        CONF_NAME: user_input[CONF_NAME].strip() or f"{lat:.4f}, {lon:.4f}",
        CONF_LATITUDE: float(where[CONF_LATITUDE]),
        CONF_LONGITUDE: float(where[CONF_LONGITUDE]),
    }


class AirQualityConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._entities: list[str] = ["zone.home"]
        self._pins: list[dict] = []

    async def _check(self, username: str, password: str) -> str | None:
        try:
            await RnmcaApi(self.hass, username, password).config()
        except AuthError:
            return "invalid_auth"
        except ApiError:
            return "cannot_connect"
        return None

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_USERNAME].lower())
            self._abort_if_unique_id_configured()
            error = await self._check(user_input[CONF_USERNAME], user_input[CONF_PASSWORD])
            if error:
                errors["base"] = error
            else:
                self._data = dict(user_input)
                return await self.async_step_locations()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required(CONF_USERNAME): str,
                vol.Required(CONF_PASSWORD): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
            }),
            errors=errors,
        )

    async def async_step_locations(self, user_input=None) -> ConfigFlowResult:
        """Page 2: pick existing locations, keep added pins, or add a new one."""
        errors = {}
        if user_input is not None:
            self._entities = list(dict.fromkeys(user_input.get(CONF_LOCATIONS) or []))
            keep = set(user_input.get(CONF_PINS) or [])
            self._pins = [pin for pin in self._pins if pin["key"] in keep]
            if user_input.get(CONF_ADD_NEW):
                return await self.async_step_new_location()
            if not self._entities and not self._pins:
                errors["base"] = "no_locations"
            else:
                return self._create()
        fields = {vol.Optional(CONF_LOCATIONS, default=self._entities): _entity_selector(multiple=True)}
        if self._pins:
            fields[vol.Optional(CONF_PINS, default=[pin["key"] for pin in self._pins])] = selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        selector.SelectOptionDict(
                            value=pin["key"],
                            label=f"{pin[CONF_NAME]} ({pin[CONF_LATITUDE]:.4f}, {pin[CONF_LONGITUDE]:.4f})",
                        )
                        for pin in self._pins
                    ],
                    multiple=True,
                    mode=selector.SelectSelectorMode.LIST,
                )
            )
        fields[vol.Optional(CONF_ADD_NEW, default=False)] = selector.BooleanSelector()
        return self.async_show_form(step_id="locations", data_schema=vol.Schema(fields), errors=errors)

    async def async_step_new_location(self, user_input=None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="new_location", menu_options=["gps", "map"])

    async def async_step_gps(self, user_input=None) -> ConfigFlowResult:
        if user_input is not None:
            self._pins.append({"key": uuid4().hex, **_pin(user_input, from_map=False)})
            return await self.async_step_locations()
        return self.async_show_form(step_id="gps", data_schema=_gps_schema(self.hass))

    async def async_step_map(self, user_input=None) -> ConfigFlowResult:
        if user_input is not None:
            self._pins.append({"key": uuid4().hex, **_pin(user_input, from_map=True)})
            return await self.async_step_locations()
        return self.async_show_form(step_id="map", data_schema=_map_schema(self.hass))

    def _create(self) -> ConfigFlowResult:
        subentries = []
        for entity_id in self._entities:
            state = self.hass.states.get(entity_id)
            subentries.append({
                "subentry_type": SUBENTRY_LOCATION,
                "title": state.name if state else entity_id,
                "data": {CONF_ENTITY_ID: entity_id},
                "unique_id": entity_id,
            })
        for pin in self._pins:
            subentries.append({
                "subentry_type": SUBENTRY_LOCATION,
                "title": pin[CONF_NAME],
                "data": {CONF_LATITUDE: pin[CONF_LATITUDE], CONF_LONGITUDE: pin[CONF_LONGITUDE]},
                "unique_id": None,
            })
        return self.async_create_entry(
            title=NAME,
            data=self._data,
            options={CONF_RADIUS: DEFAULT_RADIUS, CONF_SHOW_PANEL: True},
            subentries=subentries,
        )

    async def async_step_reauth(self, entry_data) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors = {}
        if user_input is not None:
            error = await self._check(entry.data[CONF_USERNAME], user_input[CONF_PASSWORD])
            if error:
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(
                    entry, data={**entry.data, CONF_PASSWORD: user_input[CONF_PASSWORD]}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            )}),
            description_placeholders={"username": entry.data[CONF_USERNAME]},
            errors=errors,
        )

    @classmethod
    @callback
    def async_get_supported_subentry_types(cls, config_entry: ConfigEntry) -> dict[str, type[ConfigSubentryFlow]]:
        return {SUBENTRY_LOCATION: LocationSubentryFlow}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return AirQualityOptionsFlow()


class AirQualityOptionsFlow(OptionsFlowWithReload):
    """Options change reloads the entry (no update listener, per HA 2026.12)."""

    async def async_step_init(self, user_input=None) -> ConfigFlowResult:
        entry = self.config_entry
        errors = {}
        if user_input is not None and int(user_input[CONF_COLD_BELOW]) >= int(user_input[CONF_HOT_ABOVE]):
            errors[CONF_HOT_ABOVE] = "temperature_order"
        elif user_input is not None:
            options = {key: value for key, value in entry.options.items() if key != CONF_TEMPERATURE_ENTITY}
            options.update({
                CONF_RADIUS: int(user_input[CONF_RADIUS]),
                CONF_SHOW_PANEL: bool(user_input[CONF_SHOW_PANEL]),
                CONF_CLEAN_LIMIT: int(user_input[CONF_CLEAN_LIMIT]),
                CONF_COLD_BELOW: int(user_input[CONF_COLD_BELOW]),
                CONF_HOT_ABOVE: int(user_input[CONF_HOT_ABOVE]),
            })
            if user_input.get(CONF_TEMPERATURE_ENTITY):
                options[CONF_TEMPERATURE_ENTITY] = user_input[CONF_TEMPERATURE_ENTITY]
            return self.async_create_entry(data=options)
        temperature = entry.options.get(CONF_TEMPERATURE_ENTITY)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required(CONF_RADIUS, default=entry.options.get(CONF_RADIUS, DEFAULT_RADIUS)): _radius_selector(),
                vol.Required(CONF_SHOW_PANEL, default=entry.options.get(CONF_SHOW_PANEL, True)): selector.BooleanSelector(),
                vol.Required(
                    CONF_CLEAN_LIMIT, default=str(entry.options.get(CONF_CLEAN_LIMIT, DEFAULT_CLEAN_LIMIT))
                ): selector.SelectSelector(selector.SelectSelectorConfig(
                    options=["1", "2", "3"], mode=selector.SelectSelectorMode.DROPDOWN, translation_key="clean_limit",
                )),
                vol.Optional(
                    CONF_TEMPERATURE_ENTITY, description={"suggested_value": temperature} if temperature else None
                ): selector.EntitySelector(selector.EntitySelectorConfig(filter=[{"domain": "sensor", "device_class": "temperature"}, {"domain": "weather"}])),
                vol.Required(
                    CONF_COLD_BELOW, default=entry.options.get(CONF_COLD_BELOW, DEFAULT_COLD_BELOW)
                ): _temperature_selector(),
                vol.Required(
                    CONF_HOT_ABOVE, default=entry.options.get(CONF_HOT_ABOVE, DEFAULT_HOT_ABOVE)
                ): _temperature_selector(),
            }),
            errors=errors,
        )


class LocationSubentryFlow(ConfigSubentryFlow):
    """Add a saved location: follow a zone, person or phone, or pin coordinates."""

    async def async_step_user(self, user_input=None) -> SubentryFlowResult:
        return self.async_show_menu(step_id="user", menu_options=["entity", "gps", "map"])

    def _taken(self, unique_id: str) -> bool:
        return any(sub.unique_id == unique_id for sub in self._get_entry().subentries.values())

    async def async_step_entity(self, user_input=None) -> SubentryFlowResult:
        errors = {}
        if user_input is not None:
            entity_id = user_input[CONF_ENTITY_ID]
            if self._taken(entity_id):
                errors["base"] = "already_saved"
            else:
                state = self.hass.states.get(entity_id)
                title = user_input.get(CONF_NAME) or (state.name if state else entity_id)
                return self.async_create_entry(title=title, data={CONF_ENTITY_ID: entity_id}, unique_id=entity_id)
        return self.async_show_form(
            step_id="entity",
            data_schema=vol.Schema({
                vol.Required(CONF_ENTITY_ID): _entity_selector(),
                vol.Optional(CONF_NAME): selector.TextSelector(),
            }),
            errors=errors,
        )

    def _save_pin(self, pin: dict) -> SubentryFlowResult:
        return self.async_create_entry(
            title=pin[CONF_NAME], data={CONF_LATITUDE: pin[CONF_LATITUDE], CONF_LONGITUDE: pin[CONF_LONGITUDE]}
        )

    async def async_step_gps(self, user_input=None) -> SubentryFlowResult:
        if user_input is not None:
            return self._save_pin(_pin(user_input, from_map=False))
        return self.async_show_form(step_id="gps", data_schema=_gps_schema(self.hass))

    async def async_step_map(self, user_input=None) -> SubentryFlowResult:
        if user_input is not None:
            return self._save_pin(_pin(user_input, from_map=True))
        return self.async_show_form(step_id="map", data_schema=_map_schema(self.hass))
