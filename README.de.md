# EZVIZ Lite

[English](README.md) | **Deutsch**

Sparsames Livebild von EZVIZ-Kameras in Home Assistant, besonders geeignet für Kameras mit Akku.

> **Hinweis:** Diese Integration ist vibe coded. Sie ist ein schlankes Livebild für alle, die so etwas brauchen. Es ist ein kleines Hobbyprojekt, kein ausgereiftes Produkt. Issues und Pull Requests sind willkommen.

Home Assistant macht hier fast nichts: Es liefert den EZVIZ-Webplayer aus und gibt der Karte beim Start ein Token. Das Video läuft **direkt von der EZVIZ-Cloud in den Browser**, der gerade zuschaut.

| | EZVIZ Lite |
|---|---|
| Entitäten | keine |
| Anfragen an EZVIZ im Ruhezustand | **keine** (Token wird erst beim ersten Stream geholt und dann wiederverwendet) |
| ffmpeg / Entschlüsselung auf dem HA-Server | nein |
| Player im Browser | nur während des Streams; danach komplett entsorgt |
| Stream endet | nach `max_seconds`, per Stopp, beim Verlassen der Ansicht oder wenn der Tab in den Hintergrund geht |

Abgeleitet von [ezviz-cloud-hass](https://github.com/bvis/ezviz-cloud-hass) (MIT), ohne Aufnahmen, Kamera-Entitäten und Server-Streaming.

## Voraussetzungen

- Ein Zugang zur **EZVIZ Open Platform** mit AppKey und AppSecret. Die Region muss zu deinem Entwicklerzugang passen.
- Die Kamera ist im **selben EZVIZ-Konto** eingebunden.
- Home Assistant 2025.1 oder neuer.

## Installation über HACS

1. HACS → ⋮ → *Benutzerdefinierte Repositories* → URL dieses Repos, Typ **Integration**.
2. *EZVIZ Lite* installieren, Home Assistant neu starten.
3. *Einstellungen → Geräte & Dienste → Integration hinzufügen → EZVIZ Lite*: Region, AppKey, AppSecret.
4. Bei Kameras mit Bildverschlüsselung: *EZVIZ Lite → Konfigurieren*, Kamera wählen und **Verifizierungscode** eintragen (Code vom Geräteaufkleber oder das in der EZVIZ-App vergebene Verschlüsselungspasswort).

Die Karte wird automatisch registriert. Eine Ressource von Hand anzulegen ist nicht nötig.

## Karte

```yaml
type: custom:ezviz-lite-card
serial: ABC123456
title: Eingang
max_seconds: 60
```

| Option | Standard | Bedeutung |
|---|---|---|
| `serial` | – | Seriennummer (der Editor listet die Kameras des Kontos) |
| `title` | – | Überschrift |
| `channel` | `1` | Kanal |
| `max_seconds` | `60` | Stream danach beenden (schont Akku-Kameras) |
| `autostart` | `false` | Sofort starten, wenn die Ansicht geöffnet wird |
| `trigger_entity` | – | Startet das Livebild, wenn diese Entität in `trigger_state` wechselt |
| `trigger_state` | `on` | Auslösender Zustand |

### Berechtigungen

Standardmäßig können nur Administratoren das Livebild starten, weil das Token die Kamera auch außerhalb von Home Assistant zugänglich macht. Unter *EZVIZ Lite → Konfigurieren → Livebild auch für Nicht-Administratoren* lässt sich das für alle Benutzer freischalten. Das Token gilt dann bis zu 7 Tage für alle Kameras des Kontos, also nur einschalten, wenn du allen Benutzern vertraust.

## Livebild per Auslöser

Jede Entität kann das Livebild starten, zum Beispiel ein Binärsensor, ein Bewegungsmelder oder ein Helfer, den eine Automation setzt.

**Karte, die auf einen Auslöser reagiert** (das Dashboard muss geöffnet sein):

```yaml
type: custom:ezviz-lite-card
serial: ABC123456
trigger_entity: binary_sensor.ausloeser
trigger_state: "on"
```

**Benachrichtigung mit Link auf eine Ansicht**, die das Livebild beim Öffnen sofort startet (Karte dort mit `autostart: true`):

```yaml
alias: Livebild bei Auslöser
triggers:
  - trigger: state
    entity_id: binary_sensor.ausloeser
    to: "on"
actions:
  - action: notify.mobile_app_<geraet>
    data:
      title: Kamera
      message: Livebild öffnen
      data:
        url: /<dashboard>/<ansicht>
mode: single
```

Die Karte startet nur bei einem **neuen** Wechsel in den Auslösezustand, nicht beim Laden der Seite, wenn die Entität schon in diesem Zustand ist.

## Fehlersuche

- **„Kein Video nach … s“**: Die Kamera schläft tief oder ist offline. In der EZVIZ-App prüfen. Akku-Kameras verweigern nach einem Stream manchmal für einige Minuten einen neuen.
- **„Zu viele gleichzeitige Zuschauer“**: Andere offene Livebilder (z. B. in der EZVIZ-App) schließen.
- **„Video ist verschlüsselt …“**: Code unter *Konfigurieren* prüfen; Groß- und Kleinschreibung zählt.
- **„AppKey/AppSecret abgelehnt“**: Werte und Region prüfen.

## Tests

```bash
pip install pytest-homeassistant-custom-component home-assistant-frontend
pytest tests
```

## Lizenz

MIT, siehe [LICENSE](LICENSE). Hinweise zu übernommenem Code und zum mitgelieferten Webplayer stehen in [NOTICE.md](NOTICE.md).

Inoffizielles Projekt, nicht mit EZVIZ verbunden. EZVIZ ist eine Marke des jeweiligen Inhabers.
