# EZVIZ Lite

**English** | [Deutsch](README.de.md)

Lightweight live view for EZVIZ cameras in Home Assistant, especially well suited to battery-powered cameras.

> **Heads-up:** This integration was vibe coded. It is a lightweight live view shared for everyone who needs one. It's a small hobby project, not a polished product. Issues and pull requests are welcome.

Home Assistant does almost nothing here: it serves the EZVIZ web player and hands the card a token when a stream starts. The video goes **directly from the EZVIZ cloud to the browser** that is watching.

| | EZVIZ Lite |
|---|---|
| Entities | none |
| Requests to EZVIZ while idle | **none** (the token is only fetched for the first stream and then reused) |
| ffmpeg / decryption on the Home Assistant server | no |
| Player in the browser | only while streaming; fully disposed of afterwards |
| Stream ends | after `max_seconds`, when stopped, when leaving the view, or when the tab goes to the background |

Derived from [ezviz-cloud-hass](https://github.com/bvis/ezviz-cloud-hass) (MIT), without recordings, camera entities or server-side streaming.

## Requirements

- Access to the **EZVIZ Open Platform** with an AppKey and AppSecret. The region must match your developer account.
- The camera is added to the **same EZVIZ account**.
- Home Assistant 2025.1 or newer.

## Installation via HACS

1. HACS → ⋮ → *Custom repositories* → URL of this repository, type **Integration**.
2. Install *EZVIZ Lite* and restart Home Assistant.
3. *Settings → Devices & services → Add integration → EZVIZ Lite*: region, AppKey, AppSecret.
4. For cameras with image encryption: *EZVIZ Lite → Configure*, select the camera and enter the **verification code** (the code on the device label, or the encryption password set in the EZVIZ app).

The card is registered automatically. There is no need to add a resource by hand.

## Card

```yaml
type: custom:ezviz-lite-card
serial: ABC123456
title: Entrance
max_seconds: 60
```

| Option | Default | Description |
|---|---|---|
| `serial` | – | Serial number (the editor lists the cameras of the account) |
| `title` | – | Heading |
| `channel` | `1` | Channel |
| `max_seconds` | `60` | End the stream after this time (saves battery) |
| `autostart` | `false` | Start immediately when the view is opened |
| `trigger_entity` | – | Starts the live view when this entity changes to `trigger_state` |
| `trigger_state` | `on` | Triggering state |

### Permissions

By default only administrators can start the live view, because the token also gives access to the camera outside Home Assistant. *EZVIZ Lite → Configure → Live view for non-administrators too* enables it for all users. The token is then valid for up to 7 days for every camera of the account, so only enable this if you trust all users.

## Live view on a trigger

Any entity can start the live view, for example a binary sensor, a motion detector or a helper set by an automation.

**Card that reacts to a trigger** (the dashboard must be open):

```yaml
type: custom:ezviz-lite-card
serial: ABC123456
trigger_entity: binary_sensor.trigger
trigger_state: "on"
```

**Notification with a link to a view** that starts the live view as soon as it opens (with `autostart: true` on the card there):

```yaml
alias: Live view on trigger
triggers:
  - trigger: state
    entity_id: binary_sensor.trigger
    to: "on"
actions:
  - action: notify.mobile_app_<device>
    data:
      title: Camera
      message: Open live view
      data:
        url: /<dashboard>/<view>
mode: single
```

The card only starts on a **new** change to the triggering state, not when the page loads while the entity is already in that state.

## Troubleshooting

- **"No video after … s"**: The camera is in deep sleep or offline. Check it in the EZVIZ app. Battery-powered cameras sometimes refuse a new stream for a few minutes after the previous one.
- **"Too many viewers at once"**: Close other open live views (e.g. in the EZVIZ app).
- **"The video is encrypted …"**: Check the code under *Configure*; it is case-sensitive.
- **"AppKey/AppSecret rejected"**: Check the values and the region.

## Tests

```bash
pip install pytest-homeassistant-custom-component home-assistant-frontend
pytest tests
```

## License

MIT, see [LICENSE](LICENSE). Notes on derived code and the bundled web player are in [NOTICE.md](NOTICE.md).

Unofficial project, not affiliated with EZVIZ. EZVIZ is a trademark of its respective owner.
