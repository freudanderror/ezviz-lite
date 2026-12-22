"""Einrichtung (Region, AppKey, AppSecret) und Optionen (Verifizierungscodes)."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import EzvizApi, EzvizAuthError, EzvizError
from .const import (
    CONF_ALLOW_USERS,
    CONF_APP_KEY,
    CONF_APP_SECRET,
    CONF_CODE,
    CONF_CODES,
    CONF_REGION,
    CONF_SERIAL,
    DOMAIN,
    REGIONS,
)

_PASSWORD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class EzvizLiteConfigFlow(ConfigFlow, domain=DOMAIN):
    """Prüft die Zugangsdaten einmal mit einer Token-Anfrage."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_APP_KEY])
            self._abort_if_unique_id_configured()
            api = EzvizApi(
                async_get_clientsession(self.hass),
                user_input[CONF_REGION],
                user_input[CONF_APP_KEY],
                user_input[CONF_APP_SECRET],
            )
            try:
                await api.async_token(force=True)
            except EzvizAuthError:
                errors["base"] = "invalid_auth"
            except EzvizError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(title="EZVIZ Lite", data=user_input)
        schema = vol.Schema(
            {
                vol.Required(CONF_REGION, default="eu"): SelectSelector(
                    SelectSelectorConfig(options=list(REGIONS), translation_key="region")
                ),
                vol.Required(CONF_APP_KEY): str,
                vol.Required(CONF_APP_SECRET): _PASSWORD,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(_entry: Any) -> EzvizLiteOptionsFlow:
        return EzvizLiteOptionsFlow()


class EzvizLiteOptionsFlow(OptionsFlow):
    """Code je Kamera speichern (leer lassen löscht ihn) und Zugriff für Nicht-Admins."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        codes: dict[str, str] = dict(self.config_entry.options.get(CONF_CODES, {}))
        errors: dict[str, str] = {}
        if user_input is not None:
            # Ohne Kamera wird nur der Schalter gespeichert, die Codes bleiben.
            if serial := (user_input.get(CONF_SERIAL) or "").strip():
                # Nicht in Großbuchstaben wandeln: Ein eigenes Verschlüsselungspasswort
                # aus der EZVIZ-App darf Kleinbuchstaben enthalten.
                code = (user_input.get(CONF_CODE) or "").strip()
                if code:
                    codes[serial] = code
                else:
                    codes.pop(serial, None)
            return self.async_create_entry(
                data={
                    **self.config_entry.options,
                    CONF_CODES: codes,
                    CONF_ALLOW_USERS: bool(user_input.get(CONF_ALLOW_USERS, False)),
                }
            )

        try:
            cameras = await self.config_entry.runtime_data.async_cameras()
        except EzvizError:
            cameras = []
            errors["base"] = "cannot_connect"
        options = [
            SelectOptionDict(
                value=c.serial,
                label=f"{c.name} ({c.serial}){' ✓' if c.serial in codes else ''}",
            )
            for c in cameras
        ]
        serial_field: Any = (
            SelectSelector(
                SelectSelectorConfig(
                    options=options, mode=SelectSelectorMode.DROPDOWN, custom_value=True
                )
            )
            if options
            else str
        )
        allow = self.config_entry.options.get(CONF_ALLOW_USERS, False)
        schema = vol.Schema(
            {
                vol.Optional(CONF_SERIAL): serial_field,
                vol.Optional(CONF_CODE): _PASSWORD,
                vol.Required(CONF_ALLOW_USERS, default=allow): BooleanSelector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
