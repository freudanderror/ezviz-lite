"""EZVIZ Lite: Livebild von EZVIZ-Kameras über die Open Platform – schlank.

Home Assistant macht hier nur zwei Dinge: Es liefert den EZVIZ-Webplayer aus
und gibt einer Karte auf Anfrage Token und Verifizierungscode. Das Video läuft
direkt von der EZVIZ-Cloud in den Browser, der gerade zuschaut. Keine
Entitäten, kein ffmpeg, keine Entschlüsselung und kein Polling auf dem Server.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from aiohttp import web
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.http import HomeAssistantView
from homeassistant.helpers.typing import ConfigType

from .api import EzvizApi
from .const import (
    CARD_FILENAME,
    CARD_URL,
    CONF_APP_KEY,
    CONF_APP_SECRET,
    CONF_REGION,
    DOMAIN,
    PLAYER_URL,
)
from .websocket import async_register_commands

type EzvizLiteConfigEntry = ConfigEntry[EzvizApi]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_FRONTEND = Path(__file__).parent / "frontend"


def _player_files(root: Path) -> dict[str, Path]:
    return {p.relative_to(root).as_posix(): p for p in root.rglob("*") if p.is_file()}


class PlayerFilesView(HomeAssistantView):
    """Liefert den mitgebrachten EZVIZ-Player samt WebAssembly-Decodern aus.

    Der Player läuft in einem Sandbox-iframe mit eigenem Ursprung und braucht
    deshalb CORS. Ausgeliefert wird nur, was im Paket liegt; alles andere ist 404.
    Langer Cache: Der Browser lädt die ~4 MB nur einmal je Version.
    """

    url = f"{PLAYER_URL}/{{filename:.+}}"
    name = f"{DOMAIN}:player"
    requires_auth = False
    cors_allowed = True

    def __init__(self, files: dict[str, Path]) -> None:
        self._files = files

    async def get(self, _request: web.Request, filename: str) -> web.FileResponse:
        if (file := self._files.get(filename)) is None:
            raise web.HTTPNotFound
        headers = {"Cache-Control": "public, max-age=31536000, immutable"}
        if file.suffix == ".wasm":
            headers["Content-Type"] = "application/wasm"
        return web.FileResponse(file, headers=headers)


async def async_setup(hass: HomeAssistant, _config: ConfigType) -> bool:
    """Karte und Player einmalig registrieren."""
    card = _FRONTEND / CARD_FILENAME
    content = await hass.async_add_executor_job(card.read_bytes)
    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(card), True)])
    # Hash im URL: eine geänderte Karte erreicht den Browser beim nächsten Laden.
    add_extra_js_url(hass, f"{CARD_URL}?v={hashlib.sha256(content).hexdigest()[:12]}")
    files = await hass.async_add_executor_job(_player_files, _FRONTEND / "ezuikit")
    hass.http.register_view(PlayerFilesView(files))
    async_register_commands(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: EzvizLiteConfigEntry) -> bool:
    """Keine Anfrage an EZVIZ beim Start: Das Token wird erst beim ersten Stream geholt."""
    entry.runtime_data = EzvizApi(
        async_get_clientsession(hass),
        entry.data[CONF_REGION],
        entry.data[CONF_APP_KEY],
        entry.data[CONF_APP_SECRET],
    )
    return True


async def async_unload_entry(_hass: HomeAssistant, _entry: EzvizLiteConfigEntry) -> bool:
    """Nichts zu stoppen: Es läuft nichts im Hintergrund."""
    return True
