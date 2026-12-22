"""Konstanten für EZVIZ Lite."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "ezviz_lite"

CONF_APP_KEY: Final = "app_key"
CONF_APP_SECRET: Final = "app_secret"
CONF_REGION: Final = "region"
# Optionen: Verifizierungscodes je Seriennummer, damit sie nicht im Dashboard-YAML stehen.
CONF_CODES: Final = "codes"
CONF_SERIAL: Final = "serial"
CONF_CODE: Final = "code"
# Optionen: Livebild auch für Nicht-Administratoren (gibt ihnen das Account-Token).
CONF_ALLOW_USERS: Final = "allow_users"

# API-Domain der EZVIZ Open Platform je Region. Ein AppKey gilt nur in seiner Region.
REGIONS: Final[dict[str, str]] = {
    "eu": "https://ieuopen.ezvizlife.com",
    "us": "https://iusopen.ezvizlife.com",
    "sa": "https://isaopen.ezvizlife.com",
    "sgp": "https://isgpopen.ezvizlife.com",
    "india": "https://iindiaopen.ezvizlife.com",
    "vn": "https://ivnopen.ezvizlife.com",
    "cn": "https://open.ys7.com",
}

# Tokens gelten 7 Tage; erneuert wird, sobald weniger als ein Tag übrig ist.
TOKEN_RENEW_MARGIN: Final = timedelta(days=1)

CARD_FILENAME: Final = "ezviz-lite-card.js"
CARD_URL: Final = f"/{DOMAIN}/{CARD_FILENAME}"
# Version im Pfad, damit ein neuer Player nicht am Browser-Cache hängen bleibt.
EZUIKIT_VERSION: Final = "9.0.23"
PLAYER_URL: Final = f"/{DOMAIN}/ezuikit/{EZUIKIT_VERSION}"
