// EZVIZ Lite – Live-Karte. Wird von der Integration ezviz_lite ausgeliefert und registriert.
//
//   type: custom:ezviz-lite-card
//   serial: ABC123456              # Seriennummer (der Editor listet die Kameras)
//   title: Eingang                 # optional
//   channel: 1                     # optional
//   max_seconds: 60                # optional: danach Stream beenden (schont Akku-Kameras)
//   autostart: false               # optional: beim Öffnen der Ansicht sofort starten
//   trigger_entity: binary_sensor.ausloeser # optional: startet bei Zustandswechsel
//   trigger_state: "on"            # optional: Zustand, der auslöst
//
// Sparsam gebaut:
// - Ohne laufenden Stream ist die Karte ein schwarzes Rechteck mit einem Knopf:
//   kein Player, kein iframe, keine Timer, keine Anfragen.
// - Der EZVIZ-Player (ezuikit, WebAssembly) entsteht erst beim Start und wird
//   beim Stopp, nach max_seconds, beim Verlassen der Ansicht oder wenn der Tab
//   in den Hintergrund geht komplett entsorgt (iframe auf about:blank, dann weg).
// - HA-Statusupdates lösen kein Neuzeichnen aus; nur trigger_entity wird verglichen.
//
// Der Player sucht sein DOM per document.getElementById und kommt nicht in HAs
// Shadow-DOM: Darum läuft er in einem Sandbox-iframe mit eigenem Ursprung.

const PLAYER_BASE = "/ezviz_lite/ezuikit/9.0.23";

const STRINGS = {
  de: {
    watch: "▶ Live ansehen",
    stop: "■ Stopp",
    connecting: "Verbinde…",
    loading: "Player wird geladen…",
    waking: "Kamera wird geweckt…",
    starting: "Video startet…",
    no_video: "Kein Video nach {s} s – schläft die Kamera oder ist sie offline?",
    player_failed: "EZVIZ-Player konnte nicht geladen werden.",
    failed: "Start fehlgeschlagen: {msg}",
    admin_only: "Nur Administratoren können das Livebild starten (freischaltbar unter EZVIZ Lite → Konfigurieren).",
    err_network: "Die Kamera antwortet nicht – WLAN-Verbindung schwach?",
    err_offline: "Die Kamera ist nicht mit EZVIZ verbunden.",
    err_token: "EZVIZ-Sitzung abgelaufen. Bitte erneut versuchen.",
    err_viewers: "Zu viele gleichzeitige Zuschauer (EZVIZ-App offen?).",
    err_permission: "Dieses Konto darf die Kamera nicht ansehen.",
    err_code: "Video ist verschlüsselt und der gespeicherte Code passt nicht. Prüfe ihn unter EZVIZ Lite → Konfigurieren (Groß-/Kleinschreibung zählt).",
    err_no_code: "Video ist verschlüsselt, aber für diese Kamera ist kein Code gespeichert (EZVIZ Lite → Konfigurieren).",
    err_device: "Die Kamera hat einen Fehler gemeldet. Bitte erneut versuchen.",
    err_service: "EZVIZ hat einen Fehler gemeldet. Später erneut versuchen.",
    l_serial: "Kamera",
    l_title: "Titel",
    l_channel: "Kanal",
    l_max_seconds: "Stoppen nach",
    l_autostart: "Beim Öffnen sofort starten",
    l_trigger_entity: "Auslöser-Entität",
    l_trigger_state: "Auslösender Zustand",
    no_code: "kein Code",
  },
  en: {
    watch: "▶ Watch live",
    stop: "■ Stop",
    connecting: "Connecting…",
    loading: "Loading player…",
    waking: "Waking camera…",
    starting: "Starting video…",
    no_video: "No video after {s} s – is the camera asleep or offline?",
    player_failed: "Couldn't load the EZVIZ player.",
    failed: "Couldn't start: {msg}",
    admin_only: "Only administrators can start the live view (can be enabled under EZVIZ Lite → Configure).",
    err_network: "The camera doesn't answer – weak Wi-Fi?",
    err_offline: "The camera isn't connected to EZVIZ.",
    err_token: "EZVIZ session expired. Try again.",
    err_viewers: "Too many viewers at once (EZVIZ app open?).",
    err_permission: "This account may not view the camera.",
    err_code: "The video is encrypted and the stored code doesn't fit. Check it under EZVIZ Lite → Configure (case matters).",
    err_no_code: "The video is encrypted but no code is stored for this camera (EZVIZ Lite → Configure).",
    err_device: "The camera reported an error. Try again.",
    err_service: "EZVIZ returned an error. Try again later.",
    l_serial: "Camera",
    l_title: "Title",
    l_channel: "Channel",
    l_max_seconds: "Stop after",
    l_autostart: "Start when the view opens",
    l_trigger_entity: "Trigger entity",
    l_trigger_state: "Triggering state",
    no_code: "no code",
  },
};

// Fehlertexte des Players (nur Englisch, aus ezuikit 9.0.23) → eigene Meldungen.
const PLAYER_ERRORS = [
  [/network (is poor|on the device side is poor|abnormality)|streaming connection is disconnected|client network timeout/i, "err_network"],
  [/not online|device does not exist/i, "err_offline"],
  [/token (expired|invalid)/i, "err_token"],
  [/simultaneous viewers|number of viewing channels/i, "err_viewers"],
  [/no permission to view/i, "err_permission"],
  [/verification code|password (error|incorrect)|decrypt/i, "err_code"],
  [/device (channel )?abnormal|channel is abnormal|device channel error/i, "err_device"],
  [/service exception|stream retrieval failed/i, "err_service"],
];

const langOf = (hass) => ((hass?.locale?.language || hass?.language || "en").startsWith("de") ? "de" : "en");
const tr = (lang, key, vars = {}) => STRINGS[lang][key].replace(/\{(\w+)\}/g, (_, k) => vars[k]);

const BTN =
  "font:inherit;border:0;cursor:pointer;color:#fff;";

class EzvizLiteCard extends HTMLElement {
  static async getConfigForm() {
    const hass = document.querySelector("home-assistant")?.hass;
    const lang = langOf(hass);
    let serial = { text: {} };
    try {
      const cams = await hass.callWS({ type: "ezviz_lite/cameras" });
      if (cams.length) {
        serial = {
          select: {
            mode: "dropdown",
            custom_value: true,
            options: cams.map((c) => ({
              value: c.serial,
              label: `${c.name} (${c.serial})${c.has_code ? "" : ` · ${tr(lang, "no_code")}`}`,
            })),
          },
        };
      }
    } catch (e) {
      // Textfeld behalten.
    }
    return {
      schema: [
        { name: "serial", required: true, selector: serial },
        { name: "title", selector: { text: {} } },
        { name: "channel", selector: { number: { min: 1, max: 64, mode: "box" } } },
        { name: "max_seconds", selector: { number: { min: 10, max: 600, unit_of_measurement: "s", mode: "box" } } },
        { name: "autostart", selector: { boolean: {} } },
        { name: "trigger_entity", selector: { entity: {} } },
        { name: "trigger_state", selector: { text: {} } },
      ],
      computeLabel: (s) => tr(lang, `l_${s.name}`),
    };
  }

  static getStubConfig() {
    return { serial: "" };
  }

  setConfig(config) {
    if (!config.serial) throw new Error("serial is required");
    const changed = JSON.stringify(config) !== JSON.stringify(this._raw);
    this._raw = config;
    this._config = { channel: 1, max_seconds: 60, autostart: false, trigger_state: "on", ...config };
    if (changed) {
      this._stop();
      this._lastTrigger = undefined;
      this._renderIdle();
    }
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) {
      this._renderIdle(); // Sprache ist jetzt bekannt
      this._maybeAutostart();
    }
    this._checkTrigger();
  }

  getCardSize() {
    return 5;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  connectedCallback() {
    this._onVisibility = () => {
      if (document.hidden) this._stop();
      else this._maybeAutostart();
    };
    document.addEventListener("visibilitychange", this._onVisibility);
    this._maybeAutostart();
  }

  disconnectedCallback() {
    document.removeEventListener("visibilitychange", this._onVisibility);
    this._stop();
  }

  // ---------- Auslöser ----------

  _maybeAutostart() {
    if (this._config?.autostart && this._hass && this.isConnected && !document.hidden && !this._frame) {
      this._play();
    }
  }

  // Startet nur bei einem *neuen* Wechsel in trigger_state – nicht beim Laden,
  // wenn die Entität zufällig schon in dem Zustand ist.
  _checkTrigger() {
    const id = this._config?.trigger_entity;
    if (!id) return;
    const st = this._hass.states[id];
    if (!st) return;
    const hit = String(st.state) === String(this._config.trigger_state);
    const stamp = hit ? st.last_changed : null;
    if (this._lastTrigger === undefined) {
      this._lastTrigger = stamp;
      return;
    }
    if (hit && stamp !== this._lastTrigger && this.isConnected && !document.hidden && !this._frame) {
      this._play();
    }
    this._lastTrigger = stamp;
  }

  // ---------- Darstellung ----------

  get _lang() {
    return langOf(this._hass);
  }

  _ensureCard() {
    if (this._card) return;
    this._card = document.createElement("ha-card");
    this._card.style.overflow = "hidden";
    this._box = document.createElement("div");
    this._box.style.cssText =
      "position:relative;aspect-ratio:16/9;background:#000;color:#fff;display:flex;flex-direction:column;gap:12px;align-items:center;justify-content:center;text-align:center";
    this._card.appendChild(this._box);
    this.appendChild(this._card);
  }

  _renderIdle(message = "") {
    if (!this._config) return;
    this._ensureCard();
    this._card.header = this._config.title || "";
    this._box.replaceChildren();
    if (message) {
      const msg = document.createElement("div");
      msg.style.cssText = "padding:0 16px;opacity:.85";
      msg.textContent = message;
      this._box.appendChild(msg);
    }
    const btn = document.createElement("button");
    btn.style.cssText = `${BTN}padding:10px 18px;border-radius:18px;background:var(--primary-color)`;
    btn.textContent = tr(this._lang, "watch");
    btn.addEventListener("click", () => this._play());
    this._box.appendChild(btn);
  }

  _setStatus(key) {
    if (!this._status) return;
    this._status.textContent = tr(this._lang, key);
  }

  // ---------- Stream ----------

  async _play() {
    if (this._frame || this._starting || !this._hass) return;
    this._starting = true;
    const run = (this._run = (this._run || 0) + 1);
    this._ensureCard();
    this._box.replaceChildren();
    this._status = document.createElement("div");
    this._status.style.cssText = "position:absolute;inset:0;display:flex;align-items:center;justify-content:center;pointer-events:none;z-index:1";
    this._box.appendChild(this._status);
    this._setStatus("connecting");

    let auth;
    try {
      auth = await this._hass.callWS({ type: "ezviz_lite/stream", serial: this._config.serial });
    } catch (err) {
      this._starting = false;
      if (run !== this._run) return;
      this._renderIdle(
        err?.code === "unauthorized" ? tr(this._lang, "admin_only") : tr(this._lang, "failed", { msg: err?.message || err?.code || err }),
      );
      return;
    }
    this._starting = false;
    // Inzwischen gestoppt, Ansicht verlassen oder Tab versteckt: nichts starten.
    if (run !== this._run || !this.isConnected || document.hidden) {
      if (run === this._run) this._renderIdle();
      return;
    }

    this._setStatus("loading");
    const { serial, channel, max_seconds } = this._config;
    const code = auth.code || "";
    const base = new URL(PLAYER_BASE, location.href).href;
    const opts = JSON.stringify({
      accessToken: auth.access_token,
      url: `ezopen://${code ? `${code}@` : ""}${auth.ezopen_host}/${serial}/${channel}.live`,
      env: { domain: auth.domain },
      staticPath: `${base}/ezuikit_static`,
      language: "en",
    }).replace(/</g, "\\u003c");

    const frame = document.createElement("iframe");
    frame.style.cssText = "border:0;width:100%;height:100%;position:absolute;inset:0";
    frame.setAttribute("allow", "autoplay; fullscreen; local-network-access; local-network");
    frame.setAttribute("sandbox", "allow-scripts");
    frame.srcdoc = `<!doctype html><html><head><meta charset="utf-8">
<style>html,body{margin:0;height:100%;background:#000;overflow:hidden}#v,#v canvas{width:100%!important;height:100%!important}#v{width:1280px!important;height:720px!important;transform-origin:0 0}</style>
<script>const send=(m)=>parent.postMessage({ezvizLite:m},"*");
const mem=new Map();const store={getItem:(k)=>(mem.has(k)?mem.get(k):null),setItem:(k,v)=>{mem.set(k,String(v));},removeItem:(k)=>{mem.delete(k);},clear:()=>mem.clear(),key:(i)=>[...mem.keys()][i]??null,get length(){return mem.size;}};
for(const n of["localStorage","sessionStorage"]){try{window[n];}catch(e){Object.defineProperty(window,n,{value:store,configurable:true});}}</script>
<script src="${base}/ezuikit.js" onerror="send({fatal:'player_failed'})"></script></head><body><div id="v"></div><script>
if(window.EZUIKit){
const fit=()=>{document.getElementById('v').style.transform='scale('+Math.min(innerWidth/1280,innerHeight/720)+')';};
fit();addEventListener('resize',fit);
const E=EZUIKit.EZUIKitPlayer.EVENTS;
const player=new EZUIKit.EZUIKitPlayer({id:'v',width:1280,height:720,loggerOptions:{level:'ERROR'},...${opts},
  handleError:(e)=>{if(e&&e.type==='handleRunTimeInfoError'&&e.data&&e.data.nErrorCode===5)return send({codeError:true});send({error:e&&(e.msg||e.data&&e.data.msg||e.type)});}});
player.eventEmitter.on(E.decoderLoaded,()=>send({stage:'waking'}));
player.eventEmitter.on(E.videoInfo,()=>send({stage:'starting'}));
player.eventEmitter.on(E.firstFrameDisplay,()=>send({ready:true}));
player.eventEmitter.on('message',(msg,type)=>{if(type==='fetchError')send({error:msg});if(type==='validateCodeError')send({codeError:true});});
// Vor dem Entfernen: Stream sauber schließen, damit die Kamera schneller wieder schläft.
addEventListener('message',(e)=>{if(e.source===parent&&e.data==='stop'){try{player.stop();}catch(_){}}});
}
</script></body></html>`;

    this._onMessage = (ev) => {
      const m = ev.source === frame.contentWindow && ev.data?.ezvizLite;
      if (!m) return;
      if (m.fatal) return this._stop(tr(this._lang, m.fatal));
      // Fehlercode 5 des Players: Bild verschlüsselt, Code fehlt oder passt nicht.
      if (m.codeError) return this._stop(tr(this._lang, code ? "err_code" : "err_no_code"));
      if ("error" in m) {
        const known = PLAYER_ERRORS.find(([re]) => re.test(m.error || ""));
        return this._stop(known ? tr(this._lang, known[1]) : tr(this._lang, "failed", { msg: m.error || "?" }));
      }
      if (m.stage) return this._setStatus(m.stage);
      if (m.ready) {
        this._ready = true;
        this._status?.remove();
        this._status = null;
      }
    };
    window.addEventListener("message", this._onMessage);

    this._frame = frame;
    this._ready = false;
    this._box.insertBefore(frame, this._status);

    const stop = document.createElement("button");
    stop.style.cssText = `${BTN}position:absolute;right:8px;bottom:8px;z-index:2;font-size:12px;padding:4px 10px;border-radius:12px;background:rgba(0,0,0,.6)`;
    stop.textContent = tr(this._lang, "stop");
    stop.addEventListener("click", () => this._stop());
    this._box.appendChild(stop);

    // Ein einziger Timer: ohne Bild → Fehlermeldung, mit Bild → regulär beenden.
    this._timer = setTimeout(
      () => this._stop(this._ready ? "" : tr(this._lang, "no_video", { s: max_seconds })),
      max_seconds * 1000,
    );
  }

  // Räumt alles weg: Timer, Listener, Player, iframe. Danach läuft nichts mehr.
  _stop(message = "") {
    this._run = (this._run || 0) + 1; // laufenden Start abbrechen
    this._starting = false;
    clearTimeout(this._timer);
    this._timer = null;
    if (this._onMessage) window.removeEventListener("message", this._onMessage);
    this._onMessage = null;
    this._status = null;
    const frame = this._frame;
    this._frame = null;
    this._ready = false;
    if (frame) {
      try {
        frame.contentWindow?.postMessage("stop", "*");
      } catch (e) {
        /* egal */
      }
      // Kurz Zeit für player.stop(), dann Kontext beenden: about:blank gibt
      // WebAssembly-Speicher, Worker und WebSockets frei, bevor das iframe geht.
      frame.style.visibility = "hidden";
      setTimeout(() => {
        frame.src = "about:blank";
        frame.removeAttribute("srcdoc");
        frame.remove();
      }, 300);
    }
    if (this._config && this._box) this._renderIdle(message);
  }
}

// Die Integration lädt diese Datei im Seitenkopf. Das Frontend tauscht beim
// Start ggf. window.customElements gegen eine Polyfill-Registry; deshalb kurz
// nach dem Laden auf der jeweils aktuellen Registry nachdefinieren.
const define = () => {
  if (!window.customElements.get("ezviz-lite-card")) {
    window.customElements.define("ezviz-lite-card", EzvizLiteCard);
  }
};
define();
const watch = setInterval(define, 250);
setTimeout(() => clearInterval(watch), 20000);

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "ezviz-lite-card")) {
  window.customCards.push({
    type: "ezviz-lite-card",
    name: "EZVIZ Lite",
    description: "Sparsames Livebild einer EZVIZ-Kamera – auf Knopfdruck, beim Öffnen oder per Auslöser",
  });
}
