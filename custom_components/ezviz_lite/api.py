"""Minimaler Client für die EZVIZ Open Platform: Token und Kameraliste. Sonst nichts."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import aiohttp
from homeassistant.util import dt as dt_util

from .const import REGIONS, TOKEN_RENEW_MARGIN

# Ergebniscodes, die bedeuten: AppKey/AppSecret falsch (statt: kurz nicht erreichbar).
_AUTH_ERROR_CODES = {"10005", "10017", "10030"}
_TIMEOUT = aiohttp.ClientTimeout(total=15)
_PAGE = 50


class EzvizError(Exception):
    """Die Open Platform war nicht erreichbar oder hat einen Fehler gemeldet."""


class EzvizAuthError(EzvizError):
    """AppKey/AppSecret wurden abgelehnt."""


@dataclass(frozen=True)
class Camera:
    """Ein Kamerakanal des Kontos."""

    serial: str
    channel: int
    name: str
    encrypted: bool


@dataclass(frozen=True)
class Token:
    """Ein Access-Token und sein Ablaufzeitpunkt."""

    value: str
    expires_at: datetime


class EzvizApi:
    """Spricht mit der Open Platform für einen AppKey in einer Region.

    Das Token wird erst geholt, wenn eine Karte einen Stream startet, und dann
    bis kurz vor Ablauf wiederverwendet: Eine ruhende Installation macht keine
    einzige Anfrage an EZVIZ.
    """

    def __init__(
        self, session: aiohttp.ClientSession, region: str, app_key: str, app_secret: str
    ) -> None:
        self._session = session
        self.domain = REGIONS[region]
        # Host in ezopen://-Adressen: Die China-Plattform will ihren eigenen.
        self.ezopen_host = "open.ys7.com" if region == "cn" else "open.ezviz.com"
        self._app_key = app_key
        self._app_secret = app_secret
        self._token: Token | None = None
        self._lock = asyncio.Lock()

    async def _post(self, path: str, data: dict[str, Any]) -> dict[str, Any]:
        try:
            async with self._session.post(
                f"{self.domain}{path}", data=data, timeout=_TIMEOUT
            ) as resp:
                resp.raise_for_status()
                body = await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise EzvizError(f"EZVIZ nicht erreichbar: {err}") from err
        if not isinstance(body, dict):
            raise EzvizError("Unerwartete Antwort von EZVIZ")
        return body

    async def _fetch_token(self) -> Token:
        body = await self._post(
            "/api/lapp/token/get", {"appKey": self._app_key, "appSecret": self._app_secret}
        )
        code = str(body.get("code"))
        if code in _AUTH_ERROR_CODES:
            raise EzvizAuthError(body.get("msg") or code)
        data = body.get("data") or {}
        try:
            return Token(
                value=data["accessToken"],
                expires_at=datetime.fromtimestamp(int(data["expireTime"]) / 1000, tz=UTC),
            )
        except (KeyError, TypeError, ValueError) as err:
            raise EzvizError(f"Token-Anfrage fehlgeschlagen: {code} {body.get('msg')}") from err

    async def async_token(self, *, force: bool = False) -> Token:
        """Ein Token, das noch mindestens einen Tag gilt."""
        async with self._lock:
            if (
                force
                or self._token is None
                or self._token.expires_at - dt_util.utcnow() < TOKEN_RENEW_MARGIN
            ):
                self._token = await self._fetch_token()
            return self._token

    async def async_cameras(self) -> list[Camera]:
        """Alle Kamerakanäle des Kontos (eine Anfrage je 50 Kameras)."""
        token = await self.async_token()
        cameras: list[Camera] = []
        while True:
            body = await self._post(
                "/api/lapp/camera/list",
                {"accessToken": token.value, "pageStart": len(cameras) // _PAGE, "pageSize": _PAGE},
            )
            if str(body.get("code")) != "200":
                raise EzvizError(f"Kameraliste fehlgeschlagen: {body.get('code')} {body.get('msg')}")
            page = body.get("data") or []
            try:
                cameras += [
                    Camera(
                        serial=c["deviceSerial"],
                        channel=int(c.get("channelNo") or 1),
                        name=c.get("channelName") or c["deviceSerial"],
                        encrypted=bool(c.get("isEncrypt")),
                    )
                    for c in page
                ]
            except (KeyError, TypeError, ValueError) as err:
                raise EzvizError(f"Unerwartete Kameraliste: {err!r}") from err
            total = int((body.get("page") or {}).get("total") or 0)
            if len(page) < _PAGE or len(cameras) >= total:
                return cameras
