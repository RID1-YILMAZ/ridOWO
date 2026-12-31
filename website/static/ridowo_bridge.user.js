// ==UserScript==
// @name         ridOWO Browser Bridge
// @namespace    https://github.com/RID1-YILMAZ/ridOWO
// @version      1.1.0
// @description  ridOWO web panel bridge (TR/EN) with silent audio wake-lock for PC, Lemur Browser & Firefox.
// @author       ridOWO
// @match        https://discord.com/*
// @match        https://ptb.discord.com/*
// @match        https://canary.discord.com/*
// @match        http://127.0.0.1:*/*
// @match        http://localhost:*/*
// @match        https://ridowo.tasarliyo.com.tr/*
// @match        https://ridowo-relay.yilmazridvan010.workers.dev/*
// @grant        GM_xmlhttpRequest
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_registerMenuCommand
// @connect      127.0.0.1
// @connect      localhost
// @connect      ridowo.tasarliyo.com.tr
// @connect      ridowo-relay.yilmazridvan010.workers.dev
// @connect      *
// @run-at       document-idle
// ==/UserScript==

(function () {
  "use strict";

  const DEFAULT_PANEL = "http://127.0.0.1:1200";
  const DEFAULT_KEY = "";
  const DEFAULT_LANG = "tr";

  const I18N = {
    tr: {
      connecting: "Bağlanıyor...",
      connected: "Panel Bağlı",
      sleeping: "Duraklatıldı (Sleep)",
      no_key: "Bridge Key girilmedi",
      no_url: "Panel URL yok",
      conn_err: "Bağlantı yok",
      timeout: "Zaman aşımı",
      bad_json: "JSON okunamadı",
      cfg: "⚙️ Ayar",
      wake_off: "🔇 Wake",
      wake_on: "🔊 Aktif",
      panel: "Panel",
      prompt_url: "ridOWO Web Panel URL (ör: http://127.0.0.1:1200):",
      prompt_key: "Bridge Key (Panel → Hesap sayfasından al):",
      menu_cfg: "ridOWO Ayarları (URL / Key)",
      menu_open: "ridOWO Paneli Aç",
      menu_lang: "Dil Değiştir (TR/EN)",
      log_connected: "Tampermonkey köprüsü bağlandı",
    },
    en: {
      connecting: "Connecting...",
      connected: "Panel Connected",
      sleeping: "Paused (Sleep)",
      no_key: "Bridge Key missing",
      no_url: "Missing Panel URL",
      conn_err: "Disconnected",
      timeout: "Request timeout",
      bad_json: "Invalid JSON response",
      cfg: "⚙️ Setup",
      wake_off: "🔇 Wake",
      wake_on: "🔊 Active",
      panel: "Panel",
      prompt_url: "ridOWO Web Panel URL (e.g. http://127.0.0.1:1200):",
      prompt_key: "Bridge Key (from Panel → Account):",
      menu_cfg: "ridOWO Settings (URL / Key)",
      menu_open: "Open ridOWO Panel",
      menu_lang: "Switch Language (TR/EN)",
      log_connected: "Tampermonkey bridge connected",
    },
  };

  let lang = GM_getValue("ridowo_lang", DEFAULT_LANG || "tr");
  if (!I18N[lang]) lang = "tr";
  const tr = (k) => (I18N[lang] && I18N[lang][k]) || I18N.en[k] || k;

  let panelUrl = String(GM_getValue("ridowo_panel_url", DEFAULT_PANEL) || DEFAULT_PANEL).replace(/\/+$/, "");
  let bridgeKey = String(GM_getValue("ridowo_bridge_key", DEFAULT_KEY) || DEFAULT_KEY);
  if (DEFAULT_KEY && !GM_getValue("ridowo_bridge_key", "")) GM_setValue("ridowo_bridge_key", DEFAULT_KEY);
  if (DEFAULT_PANEL && !GM_getValue("ridowo_panel_url", "")) GM_setValue("ridowo_panel_url", DEFAULT_PANEL);

  let wakelockOn = GM_getValue("ridowo_wakelock", false);
  let audioCtx = null, oscNode = null, gainNode = null;
  let lastState = { online: false, sleep: false, pray_sleep: false, captcha: false };
  let minimized = GM_getValue("ridowo_min", false);
  let statusKey = bridgeKey ? "connecting" : "no_key";
  let statusExtra = "";

  function toggleLang() {
    lang = lang === "tr" ? "en" : "tr";
    GM_setValue("ridowo_lang", lang);
    render();
  }

  function gmReq(method, path, data, cb) {
    if (!panelUrl) return cb && cb(new Error(tr("no_url")));
    GM_xmlhttpRequest({
      method,
      url: panelUrl + path,
      headers: {
        "Content-Type": "application/json",
        "X-Bridge-Key": bridgeKey || "",
      },
      data: data ? JSON.stringify(data) : undefined,
      timeout: 8000,
      onload(res) {
        try {
          const json = JSON.parse(res.responseText || "{}");
          if (res.status >= 200 && res.status < 300) {
            cb && cb(null, json);
          } else {
            cb && cb(new Error(json.error || ("HTTP " + res.status)), json);
          }
        } catch (e) {
          cb && cb(new Error(tr("bad_json")));
        }
      },
      onerror() { cb && cb(new Error(tr("conn_err"))); },
      ontimeout() { cb && cb(new Error(tr("timeout"))); },
    });
  }

  function toggleAudioWakeLock(force) {
    wakelockOn = typeof force === "boolean" ? force : !wakelockOn;
    GM_setValue("ridowo_wakelock", wakelockOn);
    try {
      if (wakelockOn) {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!audioCtx && AC) {
          audioCtx = new AC();
          oscNode = audioCtx.createOscillator();
          gainNode = audioCtx.createGain();
          gainNode.gain.value = 0.0001;
          oscNode.frequency.value = 20;
          oscNode.connect(gainNode);
          gainNode.connect(audioCtx.destination);
          oscNode.start();
        }
        if (audioCtx && audioCtx.state === "suspended") audioCtx.resume();
        if (navigator.wakeLock && navigator.wakeLock.request) {
          navigator.wakeLock.request("screen").catch(() => {});
        }
      } else if (audioCtx && audioCtx.state === "running") {
        audioCtx.suspend();
      }
    } catch (e) {}
    render();
  }

  function getCurrentChannelId() {
    const m = location.pathname.match(/\/channels\/\d+\/(\d+)/);
    return m ? m[1] : "";
  }

  function detectCaptchaInDOM() {
    const body = (document.body && document.body.innerText) ? document.body.innerText.toLowerCase() : "";
    return body.includes("please complete your captcha") || body.includes("are you a real human");
  }

  function sendHeartbeat(extraLog) {
    if (!bridgeKey) {
      statusKey = "no_key"; statusExtra = ""; render(); return;
    }
    gmReq("POST", "/api/bridge/heartbeat", {
      channel_id: getCurrentChannelId(),
      url: location.pathname,
      captcha: detectCaptchaInDOM(),
      log: extraLog || "",
      source: "tampermonkey",
      lang,
    }, (err, res) => {
      if (err) {
        lastState.online = false;
        statusKey = "conn_err";
        statusExtra = err.message && err.message !== tr("conn_err") ? ": " + err.message : "";
      } else {
        lastState = Object.assign({ online: true }, res.state || {});
        statusKey = lastState.sleep ? "sleeping" : "connected";
        statusExtra = "";
      }
      render();
    });
  }

  function promptConfig() {
    const u = prompt(tr("prompt_url"), panelUrl);
    if (u !== null && u.trim()) {
      panelUrl = u.trim().replace(/\/+$/, "");
      GM_setValue("ridowo_panel_url", panelUrl);
    }
    const k = prompt(tr("prompt_key"), bridgeKey);
    if (k !== null) {
      bridgeKey = k.trim();
      GM_setValue("ridowo_bridge_key", bridgeKey);
    }
    sendHeartbeat(tr("log_connected"));
  }

  GM_registerMenuCommand(tr("menu_cfg"), promptConfig);
  GM_registerMenuCommand(tr("menu_lang"), toggleLang);
  GM_registerMenuCommand(tr("menu_open"), () => window.open(panelUrl, "_blank"));

  const box = document.createElement("div");
  box.id = "ridowo-bridge-widget";
  box.style.cssText = "position:fixed;right:12px;bottom:14px;z-index:99999;font-family:system-ui,sans-serif;font-size:12px;color:#fef2f2;background:#1a0d11ee;border:1px solid #ef444466;border-radius:12px;padding:10px 12px;min-width:205px;box-shadow:0 8px 24px rgba(0,0,0,.45);backdrop-filter:blur(6px);";
  document.body.appendChild(box);

  function render() {
    if (minimized) {
      box.style.minWidth = "auto";
      box.innerHTML = `<button id="rw-exp" style="background:none;border:none;color:#fca5a5;cursor:pointer;font-weight:700;padding:2px 4px;">🤖 ${lastState.online ? "🟢" : "🔴"}</button>`;
      box.querySelector("#rw-exp").onclick = () => { minimized = false; GM_setValue("ridowo_min", false); render(); };
      return;
    }
    box.style.minWidth = "205px";
    const statusText = tr(statusKey) + statusExtra;
    box.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;gap:6px;">
        <b style="color:#ef4444;">ridOWO Bridge</b>
        <div style="display:flex;align-items:center;gap:4px;">
          <button id="rw-lang" style="background:#ffffff14;border:1px solid #ffffff33;color:#fff;border-radius:6px;padding:2px 6px;cursor:pointer;font-size:10px;font-weight:700;">${lang.toUpperCase()}</button>
          <button id="rw-min" style="background:none;border:none;color:#fca5a5;cursor:pointer;font-size:14px;">—</button>
        </div>
      </div>
      <div style="font-size:11px;opacity:.9;margin-bottom:8px;">${lastState.online ? "🟢" : "🔴"} ${statusText}</div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;">
        <button id="rw-cfg" style="flex:1;background:#ef444422;border:1px solid #ef444455;color:#fff;border-radius:8px;padding:5px 7px;cursor:pointer;font-size:11px;">${tr("cfg")}</button>
        <button id="rw-wl" style="flex:1;background:${wakelockOn ? "#10b98133" : "#ffffff14"};border:1px solid ${wakelockOn ? "#10b981" : "#ffffff33"};color:#fff;border-radius:8px;padding:5px 7px;cursor:pointer;font-size:11px;">${wakelockOn ? tr("wake_on") : tr("wake_off")}</button>
        <a href="${panelUrl}" target="_blank" rel="noopener" style="flex:1;text-align:center;text-decoration:none;background:#ef4444;color:#fff;border-radius:8px;padding:5px 7px;font-size:11px;font-weight:600;">${tr("panel")}</a>
      </div>`;
    box.querySelector("#rw-min").onclick = () => { minimized = true; GM_setValue("ridowo_min", true); render(); };
    box.querySelector("#rw-lang").onclick = toggleLang;
    box.querySelector("#rw-cfg").onclick = promptConfig;
    box.querySelector("#rw-wl").onclick = () => toggleAudioWakeLock();
  }

  render();
  if (wakelockOn) toggleAudioWakeLock(true);
  const isDiscord = /discord\.com$/.test(location.hostname);
  if (!isDiscord) {
    const enterBox = document.getElementById("ridowo-tm-enter");
    if (enterBox && bridgeKey) {
      enterBox.style.display = "block";
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn sm";
      btn.style.width = "100%";
      btn.textContent = lang === "tr" ? "🟢 Tampermonkey ile Panele Gir" : "🟢 Enter Panel via Tampermonkey";
      btn.onclick = () => {
        gmReq("POST", "/api/bridge/session", { username: "" }, (err, res) => {
          if (!err && res && res.ok) location.href = res.redirect || "/";
          else alert((err && err.message) || tr("conn_err"));
        });
      };
      enterBox.innerHTML = "";
      enterBox.appendChild(btn);
    }
    return;
  }
  sendHeartbeat();
  setInterval(() => sendHeartbeat(), 10000);
})();
