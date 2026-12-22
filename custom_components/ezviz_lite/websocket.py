"""Die zwei Websocket-Befehle, die die Karte braucht."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .api import EzvizAuthError, EzvizError
from .const import CONF_ALLOW_USERS, CONF_CODES, DOMAIN

if TYPE_CHECKING:
    from . import EzvizLiteConfigEntry


def async_register_commands(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_stream)
    websocket_api.async_register_command(hass, ws_cameras)


def _entries(hass: HomeAssistant) -> list[EzvizLiteConfigEntry]:
    return [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.state is ConfigEntryState.LOADED
    ]


# Token und Code erlauben es, die Kamera auch außerhalb von HA anzusehen: standardmäßig
# nur für Admins, für alle anderen nur, wenn das Konto es in den Optionen erlaubt.
@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/stream", vol.Required("serial"): str}
)
@websocket_api.async_response
async def ws_stream(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Token, API-Domain und gespeicherten Code für eine Kamera."""
    entries = _entries(hass)
    if not entries:
        connection.send_error(msg["id"], "not_loaded", "EZVIZ Lite ist nicht eingerichtet")
        return
    serial = msg["serial"]
    # Das Konto mit gespeichertem Code für diese Kamera gewinnt, sonst das erste.
    entry = next((e for e in entries if serial in e.options.get(CONF_CODES, {})), entries[0])
    if not connection.user.is_admin and not entry.options.get(CONF_ALLOW_USERS, False):
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, "Unauthorized")
        return
    api = entry.runtime_data
    try:
        token = await api.async_token()
    except EzvizAuthError as err:
        connection.send_error(msg["id"], "auth", f"AppKey/AppSecret abgelehnt: {err}")
        return
    except EzvizError as err:
        connection.send_error(msg["id"], "token", str(err))
        return
    result: dict[str, Any] = {
        "access_token": token.value,
        "domain": api.domain,
        "ezopen_host": api.ezopen_host,
    }
    if code := entry.options.get(CONF_CODES, {}).get(serial):
        result["code"] = code
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/cameras"})
@websocket_api.async_response
async def ws_cameras(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Kameraliste für den Karteneditor (nur beim Bearbeiten, nie im Betrieb)."""
    cameras = []
    for entry in _entries(hass):
        codes = entry.options.get(CONF_CODES, {})
        try:
            found = await entry.runtime_data.async_cameras()
        except EzvizError as err:
            connection.send_error(msg["id"], "api", str(err))
            return
        cameras += [
            {"serial": c.serial, "channel": c.channel, "name": c.name, "has_code": c.serial in codes}
            for c in found
        ]
    connection.send_result(msg["id"], cameras)
