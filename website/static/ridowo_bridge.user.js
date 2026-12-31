// ==UserScript==
// @name         ridOWO Browser Bridge
// @namespace    https://github.com/RID1-YILMAZ/ridOWO
// @version      1.0.0
// @description  ridOWO web paneli ile tarayıcı (PC / Lemur Browser / Firefox) arasında açık kaynaklı köprü + sesli wakelock.
// @author       ridOWO
// @match        https://discord.com/*
// @match        https://ptb.discord.com/*
// @match        https://canary.discord.com/*
// @grant        GM_xmlhttpRequest
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_registerMenuCommand
// @connect      127.0.0.1
// @connect      localhost
// @connect      ridowo.tasarliyo.com.tr
// @connect      *
// @run-at       document-idle
// ==/UserScript==

(function () {
  "use strict";

  const DEFAULT_PANEL = "http://127.0.0.1:1200";
  let panelUrl = GM_getValue("ridowo_panel_url", DEFAULT_PANEL).replace(/\/+$/, "");
  let bridgeKey = GM_getValue("ridowo_bridge_key", "");
  let wakelockOn = GM_getValue("ridowo_wakelock", false);
  let audioCtx = null, oscNode = null, gainNode = null;
  let lastState = { online: false, sleep: false, pray_sleep: false, captcha: false };
  let minimized = GM_getValue("ridowo_min", false);

  function gmReq(method, path, data, cb) {
    if (!panelUrl) return cb && cb(new Error("Panel URL yok"));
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
          cb && cb(res.status >= 200 && res.status < 300 ? null : new Error(json.error || ("HTTP " + res.status)), json);
        } catch (e) {
          cb && cb(new Error("JSON parse hatasi"));
        }
      },
      onerror() { cb && cb(new Error("Baglanti hatasi")); },
      ontimeout() { cb && cb(new Error("Zaman asimi")); },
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
          gainNode.gain.value = 0.0001; // duyulmaz seviye
          oscNode.frequency.value = 20;
          oscNode.connect(gainNode);
          gainNode.connect(audioCtx.destination);
          oscNode.start();
        }
        if (audioCtx && audioCtx.state === "suspended") audioCtx.resume();
        if (navigator.wakeLock && navigator.wakeLock.request) {
          navigator.wakeLock.request("screen").catch(() => {});
        }
      } else {
        if (audioCtx && audioCtx.state === "running") audioCtx.suspend();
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
    if (!bridgeKey) { render("Bridge Key girilmedi"); return; }
    const cap = detectCaptchaInDOM();
    gmReq("POST", "/api/bridge/heartbeat", {
      channel_id: getCurrentChannelId(),
      url: location.pathname,
      captcha: cap,
      log: extraLog || "",
      source: "tampermonkey",
    }, (err, res) => {
      if (err) {
        lastState.online = false;
        render("Bağlantı yok: " + err.message);
      } else {
        lastState = Object.assign({ online: true }, res.state || {});
        render(lastState.sleep ? "Duraklatıldı (Sleep)" : "Panel Bağlı");
      }
    });
  }

  function promptConfig() {
    const u = prompt("ridOWO Web Panel URL (ör: http://127.0.0.1:1200):", panelUrl);
    if (u !== null && u.trim()) {
      panelUrl = u.trim().replace(/\/+$/, "");
      GM_setValue("ridowo_panel_url", panelUrl);
    }
    const k = prompt("Bridge Key (Panel → Hesap sayfasından al):", bridgeKey);
    if (k !== null) {
      bridgeKey = k.trim();
      GM_setValue("ridowo_bridge_key", bridgeKey);
    }
    sendHeartbeat("Tampermonkey köprüsü bağlandı");
  }

  GM_registerMenuCommand("ridOWO Ayarları (URL / Key)", promptConfig);
  GM_registerMenuCommand("ridOWO Paneli Aç", () => window.open(panelUrl, "_blank"));

  const box = document.createElement("div");
  box.id = "ridowo-bridge-widget";
  box.style.cssText = "position:fixed;right:12px;bottom:14px;z-index:99999;font-family:system-ui,sans-serif;font-size:12px;color:#fef2f2;background:#1a0d11ee;border:1px solid #ef444466;border-radius:12px;padding:10px 12px;min-width:190px;box-shadow:0 8px 24px rgba(0,0,0,.45);backdrop-filter:blur(6px);";
  document.body.appendChild(box);

  let statusText = bridgeKey ? "Bağlanıyor..." : "Bridge Key gerekli";
  function render(st) {
    if (typeof st === "string") statusText = st;
    if (minimized) {
      box.style.minWidth = "auto";
      box.innerHTML = `<button id="rw-exp" style="background:none;border:none;color:#fca5a5;cursor:pointer;font-weight:700;padding:2px 4px;">🤖 ${lastState.online ? "🟢" : "🔴"}</button>`;
      box.querySelector("#rw-exp").onclick = () => { minimized = false; GM_setValue("ridowo_min", false); render(); };
      return;
    }
    box.style.minWidth = "190px";
    box.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;gap:8px;">
        <b style="color:#ef4444;">ridOWO Bridge</b>
        <button id="rw-min" style="background:none;border:none;color:#fca5a5;cursor:pointer;font-size:14px;">—</button>
      </div>
      <div style="font-size:11px;opacity:.9;margin-bottom:8px;">${lastState.online ? "🟢" : "🔴"} ${statusText}</div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;">
        <button id="rw-cfg" style="flex:1;background:#ef444422;border:1px solid #ef444455;color:#fff;border-radius:8px;padding:5px 7px;cursor:pointer;font-size:11px;">⚙️ Ayar</button>
        <button id="rw-wl" style="flex:1;background:${wakelockOn ? "#10b98133" : "#ffffff14"};border:1px solid ${wakelockOn ? "#10b981" : "#ffffff33"};color:#fff;border-radius:8px;padding:5px 7px;cursor:pointer;font-size:11px;">${wakelockOn ? "🔊 Aktif" : "🔇 Wake"}</button>
        <a href="${panelUrl}" target="_blank" rel="noopener" style="flex:1;text-align:center;text-decoration:none;background:#ef4444;color:#fff;border-radius:8px;padding:5px 7px;font-size:11px;font-weight:600;">Panel</a>
      </div>`;
    box.querySelector("#rw-min").onclick = () => { minimized = true; GM_setValue("ridowo_min", true); render(); };
    box.querySelector("#rw-cfg").onclick = promptConfig;
    box.querySelector("#rw-wl").onclick = () => toggleAudioWakeLock();
  }

  render();
  if (wakelockOn) toggleAudioWakeLock(true);
  sendHeartbeat();
  setInterval(() => sendHeartbeat(), 10000);
})();
