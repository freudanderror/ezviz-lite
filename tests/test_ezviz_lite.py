"""Tests für EZVIZ Lite gegen eine simulierte Open Platform."""

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ezviz_lite.const import DOMAIN

EU = "https://ieuopen.ezvizlife.com"
DATA = {"region": "eu", "app_key": "key", "app_secret": "secret"}
TOKEN_OK = {"code": "200", "data": {"accessToken": "tok-1", "expireTime": 4102444800000}}
CAMS = {
    "code": "200",
    "data": [{"deviceSerial": "ABC123456", "channelNo": 1, "channelName": "Kamera 1", "isEncrypt": 1}],
    "page": {"total": 1},
}


async def _setup(hass: HomeAssistant, options=None) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, data=DATA, unique_id="key", options=options or {})
    entry.add_to_hass(hass)
    assert await async_setup_component(hass, "http", {})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_flow_ok(hass, aioclient_mock):
    aioclient_mock.post(f"{EU}/api/lapp/token/get", json=TOKEN_OK)
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert r["type"] is FlowResultType.FORM
    r = await hass.config_entries.flow.async_configure(r["flow_id"], DATA)
    assert r["type"] is FlowResultType.CREATE_ENTRY
    assert r["data"] == DATA


async def test_flow_bad_key(hass, aioclient_mock):
    aioclient_mock.post(f"{EU}/api/lapp/token/get", json={"code": "10017", "msg": "appKey not exist"})
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], DATA)
    assert r["type"] is FlowResultType.FORM
    assert r["errors"] == {"base": "invalid_auth"}


async def test_setup_makes_no_requests(hass, aioclient_mock):
    await _setup(hass)
    assert aioclient_mock.call_count == 0  # ruhend: keine einzige Anfrage an EZVIZ
    assert hass.states.async_all() == []  # keine Entitäten


async def test_stream_token_cached_and_code(hass, aioclient_mock, hass_ws_client):
    aioclient_mock.post(f"{EU}/api/lapp/token/get", json=TOKEN_OK)
    await _setup(hass, {"codes": {"ABC123456": "abcDEF12"}})
    ws = await hass_ws_client(hass)
    for i in (1, 2, 3):
        await ws.send_json({"id": i, "type": f"{DOMAIN}/stream", "serial": "ABC123456"})
        msg = await ws.receive_json()
        assert msg["success"], msg
        assert msg["result"] == {
            "access_token": "tok-1",
            "domain": EU,
            "ezopen_host": "open.ezviz.com",
            "code": "abcDEF12",  # Kleinbuchstaben bleiben erhalten
        }
    assert aioclient_mock.call_count == 1  # Token einmal geholt, dann gecacht


async def test_stream_admin_only(hass, aioclient_mock, hass_ws_client, hass_read_only_access_token):
    await _setup(hass)
    ws = await hass_ws_client(hass, hass_read_only_access_token)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/stream", "serial": "X"})
    msg = await ws.receive_json()
    assert not msg["success"] and msg["error"]["code"] == "unauthorized"


async def test_cameras_and_options(hass, aioclient_mock, hass_ws_client):
    aioclient_mock.post(f"{EU}/api/lapp/token/get", json=TOKEN_OK)
    aioclient_mock.post(f"{EU}/api/lapp/camera/list", json=CAMS)
    entry = await _setup(hass)
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/cameras"})
    msg = await ws.receive_json()
    assert msg["result"] == [{"serial": "ABC123456", "channel": 1, "name": "Kamera 1", "has_code": False}]

    r = await hass.config_entries.options.async_init(entry.entry_id)
    assert r["type"] is FlowResultType.FORM
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"serial": "ABC123456", "code": "abcDEF12"})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["codes"] == {"ABC123456": "abcDEF12"}

    # Leer speichern löscht den Code wieder.
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"serial": "ABC123456"})
    assert entry.options["codes"] == {}


async def test_player_files_served(hass, aioclient_mock, hass_client_no_auth):
    await _setup(hass)
    client = await hass_client_no_auth()
    r = await client.get("/ezviz_lite/ezuikit/9.0.23/ezuikit.js")
    assert r.status == 200 and "immutable" in r.headers["Cache-Control"]
    r = await client.get("/ezviz_lite/ezuikit/9.0.23/../manifest.json")
    assert r.status == 404
    r = await client.get("/ezviz_lite/ezviz-lite-card.js")
    assert r.status == 200


async def test_stream_non_admin_when_allowed(hass, aioclient_mock, hass_ws_client, hass_read_only_access_token):
    aioclient_mock.post(f"{EU}/api/lapp/token/get", json=TOKEN_OK)
    await _setup(hass, {"allow_users": True})
    ws = await hass_ws_client(hass, hass_read_only_access_token)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/stream", "serial": "ABC123456"})
    msg = await ws.receive_json()
    assert msg["success"] and msg["result"]["access_token"] == "tok-1"
    # Die Kameraliste bleibt Admins vorbehalten.
    await ws.send_json({"id": 2, "type": f"{DOMAIN}/cameras"})
    msg = await ws.receive_json()
    assert not msg["success"] and msg["error"]["code"] == "unauthorized"


async def test_options_toggle_only_keeps_codes(hass, aioclient_mock):
    aioclient_mock.post(f"{EU}/api/lapp/token/get", json=TOKEN_OK)
    aioclient_mock.post(f"{EU}/api/lapp/camera/list", json=CAMS)
    entry = await _setup(hass, {"codes": {"ABC123456": "abc"}})
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"allow_users": True})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {"codes": {"ABC123456": "abc"}, "allow_users": True}
