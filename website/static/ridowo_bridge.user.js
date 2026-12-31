// ==UserScript==
// @name         ridOWO Standalone (Browser Module)
// @namespace    https://github.com/RID1-YILMAZ/ridOWO
// @version      2.0.0
// @description  Termux/PC/Bridge Key gerektirmeyen saf tarayıcı ridOWO modülü (TR/EN, sesli wake-lock, opsiyonel panel bağlantısı).
// @author       ridOWO
// @match        https://discord.com/*
// @match        https://ptb.discord.com/*
// @match        https://canary.discord.com/*
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_xmlhttpRequest
// @grant        GM_registerMenuCommand
// @connect      127.0.0.1
// @connect      localhost
// @connect      *
// @run-at       document-idle
// ==/UserScript==

(function () {
  "use strict";

  const I18N = {
    tr: {
      title: "ridOWO Standalone",
      start: "▶ Başlat",
      stop: "⏹ Durdur",
      running: "Çalışıyor",
      stopped: "Durduruldu",
      captcha: "CAPTCHA algılandı! Duraklatıldı.",
      wake_off: "🔇 Wake",
      wake_on: "🔊 Aktif",
      prefix: "Prefix",
      hunt: "Hunt (h)",
      battle: "Battle (b)",
      pray: "Pray",
      curse: "Curse",
      owo: "OwO",
      target: "Hedef ID / @ (opsiyonel)",
      sent: "Gönderilen",
      last: "Son",
      no_box: "Mesaj kutusu bulunamadı — bir kanal aç.",
      sync_title: "Opsiyonel Web Panel Köprüsü",
      sync_url: "Panel URL (opsiyonel)",
      sync_key: "Bridge Key (opsiyonel)",
      menu_lang: "Dil Değiştir (TR/EN)",
      menu_toggle: "Başlat / Durdur",
      resume: "Devam Et",
    },
    en: {
      title: "ridOWO Standalone",
      start: "▶ Start",
      stop: "⏹ Stop",
      running: "Running",
      stopped: "Stopped",
      captcha: "CAPTCHA detected! Paused.",
      wake_off: "🔇 Wake",
      wake_on: "🔊 Active",
      prefix: "Prefix",
      hunt: "Hunt (h)",
      battle: "Battle (b)",
      pray: "Pray",
      curse: "Curse",
      owo: "OwO",
      target: "Target ID / @ (optional)",
      sent: "Sent",
      last: "Last",
      no_box: "Message box not found — open a channel.",
      sync_title: "Optional Web Panel Sync",
      sync_url: "Panel URL (optional)",
      sync_key: "Bridge Key (optional)",
      menu_lang: "Switch Language (TR/EN)",
      menu_toggle: "Start / Stop",
      resume: "Resume",
    },
  };

  const DEF = {
    lang: "tr",
    prefix: "owo",
    hunt: true,
    battle: true,
    pray: false,
    curse: false,
    owo: true,
    target: "",
    minSec: 16,
    maxSec: 22,
    wakelock: false,
    minimized: false,
    panelUrl: "",
    bridgeKey: "",
  };

  let cfg = Object.assign({}, DEF, GM_getValue("ridowo_standalone_cfg", {}));
  if (!I18N[cfg.lang]) cfg.lang = "tr";
  const tr = (k) => (I18N[cfg.lang] && I18N[cfg.lang][k]) || I18N.en[k] || k;
  const saveCfg = () => GM_setValue("ridowo_standalone_cfg", cfg);

  let running = false, captchaHit = false, timer = null, sentCount = 0, lastMsg = "—", queue = [];
  let audioCtx = null, oscNode = null, gainNode = null;

  function applyWakeLock(on) {
    cfg.wakelock = !!on;
    saveCfg();
    try {
      if (cfg.wakelock) {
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

  function detectCaptcha() {
    const txt = (document.body && document.body.innerText) ? document.body.innerText.toLowerCase() : "";
    return txt.includes("please complete your captcha") || txt.includes("are you a real human");
  }

  function beep() {
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      const c = new AC(), o = c.createOscillator(), g = c.createGain();
      g.gain.value = 0.15; o.frequency.value = 880;
      o.connect(g); g.connect(c.destination);
      o.start(); setTimeout(() => { o.stop(); c.close(); }, 350);
    } catch (e) {}
  }

  function getComposer() {
    return (
      document.querySelector('div[role="textbox"][data-slate-editor="true"]') ||
      document.querySelector('div[role="textbox"][contenteditable="true"]')
    );
  }

  function sendToDiscord(text) {
    const box = getComposer();
    if (!box) { lastMsg = tr("no_box"); render(); return false; }
    try {
      box.focus();
      document.execCommand("selectAll", false, null);
      document.execCommand("insertText", false, text);
      setTimeout(() => {
        const ev = new KeyboardEvent("keydown", { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true, cancelable: true });
        box.dispatchEvent(ev);
      }, 120);
      sentCount++; lastMsg = text;
      optionalPanelSync(text, false);
      render();
      return true;
    } catch (e) { lastMsg = String(e.message || e); render(); return false; }
  }

  function optionalPanelSync(logText, isCap) {
    if (!cfg.panelUrl || !cfg.bridgeKey) return;
    const base = cfg.panelUrl.replace(/\/+$/, "");
    try {
      GM_xmlhttpRequest({
        method: "POST",
        url: base + "/api/bridge/heartbeat",
        headers: { "Content-Type": "application/json", "X-Bridge-Key": cfg.bridgeKey },
        data: JSON.stringify({ log: logText || "", captcha: !!isCap, source: "tampermonkey-standalone", lang: cfg.lang }),
        timeout: 5000,
      });
    } catch (e) {}
  }

  function buildQueue() {
    const p = (cfg.prefix || "owo").trim();
    const tgt = (cfg.target || "").trim();
    const q = [];
    if (cfg.hunt) q.push(`${p} h`);
    if (cfg.battle) q.push(`${p} b`);
    if (cfg.owo) q.push(`${p}`);
    if (cfg.pray) q.push(tgt ? `${p} pray ${tgt}` : `${p} pray`);
    if (cfg.curse) q.push(tgt ? `${p} curse ${tgt}` : `${p} curse`);
    return q;
  }

  function nextDelayMs() {
    const mn = Math.max(5, Number(cfg.minSec) || 16);
    const mx = Math.max(mn, Number(cfg.maxSec) || 22);
    return (mn + Math.random() * (mx - mn)) * 1000;
  }

  function tick() {
    if (!running) return;
    if (detectCaptcha()) {
      running = false; captchaHit = true; lastMsg = tr("captcha");
      beep(); optionalPanelSync(tr("captcha"), true); render(); return;
    }
    if (!queue.length) queue = buildQueue();
    if (queue.length) sendToDiscord(queue.shift());
    timer = setTimeout(tick, nextDelayMs());
  }

  function toggleRun() {
    if (running) { running = false; clearTimeout(timer); timer = null; }
    else { captchaHit = false; running = true; queue = buildQueue(); tick(); }
    render();
  }

  GM_registerMenuCommand(tr("menu_toggle"), toggleRun);
  GM_registerMenuCommand(tr("menu_lang"), () => { cfg.lang = cfg.lang === "tr" ? "en" : "tr"; saveCfg(); render(); });

  const root = document.createElement("div");
  root.id = "ridowo-standalone-ui";
  root.style.cssText =
    "position:fixed;right:12px;bottom:14px;z-index:99999;font-family:system-ui,sans-serif;font-size:12px;color:#fef2f2;" +
    "background:#1a0d11f2;border:1px solid #ef444466;border-radius:14px;padding:10px 12px;width:236px;max-width:92vw;" +
    "box-shadow:0 10px 28px rgba(0,0,0,.5);backdrop-filter:blur(6px);";
  document.body.appendChild(root);

  function render() {
    if (cfg.minimized) {
      root.style.width = "auto";
      root.innerHTML = `<button id="rs-exp" style="background:none;border:none;color:#fff;cursor:pointer;font-weight:700;padding:2px 6px;">🤖 ${captchaHit ? "⚠️" : running ? "🟢" : "⚪"}</button>`;
      root.querySelector("#rs-exp").onclick = () => { cfg.minimized = false; saveCfg(); render(); };
      return;
    }
    root.style.width = "236px";
    const statusLine = captchaHit ? `⚠️ ${tr("captcha")}` : running ? `🟢 ${tr("running")}` : `⚪ ${tr("stopped")}`;
    const chk = (id, val, lbl) => `<label style="display:flex;align-items:center;gap:4px;font-size:11px;cursor:pointer;"><input type="checkbox" id="${id}" ${val ? "checked" : ""}>${lbl}</label>`;
    root.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;gap:6px;">
        <b style="color:#fbbf24;">${tr("title")}</b>
        <div style="display:flex;gap:4px;align-items:center;">
          <button id="rs-lang" style="background:#ffffff18;border:1px solid #ffffff33;color:#fff;border-radius:6px;padding:2px 6px;cursor:pointer;font-size:10px;font-weight:700;">${cfg.lang.toUpperCase()}</button>
          <button id="rs-min" style="background:none;border:none;color:#fca5a5;cursor:pointer;font-size:15px;">—</button>
        </div>
      </div>
      <div style="font-size:11px;margin-bottom:8px;color:${captchaHit ? "#fca5a5" : "#fef2f2"};">${statusLine}</div>
      <div style="display:flex;gap:6px;margin-bottom:8px;">
        <button id="rs-run" style="flex:1.4;background:${running ? "#dc2626" : "#16a34a"};border:0;color:#fff;border-radius:8px;padding:7px 8px;cursor:pointer;font-weight:700;font-size:12px;">${running ? tr("stop") : captchaHit ? tr("resume") : tr("start")}</button>
        <button id="rs-wl" style="flex:1;background:${cfg.wakelock ? "#10b98133" : "#ffffff14"};border:1px solid ${cfg.wakelock ? "#10b981" : "#ffffff33"};color:#fff;border-radius:8px;padding:7px 6px;cursor:pointer;font-size:11px;">${cfg.wakelock ? tr("wake_on") : tr("wake_off")}</button>
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:5px;margin-bottom:8px;">
        ${chk("rs-hunt", cfg.hunt, tr("hunt"))}
        ${chk("rs-battle", cfg.battle, tr("battle"))}
        ${chk("rs-owo", cfg.owo, tr("owo"))}
        ${chk("rs-pray", cfg.pray, tr("pray"))}
        ${chk("rs-curse", cfg.curse, tr("curse"))}
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:4px;margin-bottom:6px;">
        <input id="rs-pfx" value="${cfg.prefix}" placeholder="${tr("prefix")}" style="width:100%;box-sizing:border-box;background:#0f0709;color:#fff;border:1px solid #ef444444;border-radius:6px;padding:4px 6px;font-size:11px;">
        <input id="rs-min-s" type="number" value="${cfg.minSec}" style="width:100%;box-sizing:border-box;background:#0f0709;color:#fff;border:1px solid #ef444444;border-radius:6px;padding:4px 6px;font-size:11px;">
        <input id="rs-max-s" type="number" value="${cfg.maxSec}" style="width:100%;box-sizing:border-box;background:#0f0709;color:#fff;border:1px solid #ef444444;border-radius:6px;padding:4px 6px;font-size:11px;">
      </div>
      <input id="rs-tgt" value="${cfg.target}" placeholder="${tr("target")}" style="width:100%;box-sizing:border-box;background:#0f0709;color:#fff;border:1px solid #ef444444;border-radius:6px;padding:4px 6px;font-size:11px;margin-bottom:6px;">
      <div style="font-size:10.5px;opacity:.8;margin-bottom:6px;word-break:break-word;">${tr("sent")}: <b>${sentCount}</b> · ${tr("last")}: ${String(lastMsg).replace(/[<>&]/g, "")}</div>
      <details style="font-size:10.5px;opacity:.85;">
        <summary style="cursor:pointer;">${tr("sync_title")}</summary>
        <input id="rs-pu" value="${cfg.panelUrl}" placeholder="${tr("sync_url")}" style="width:100%;box-sizing:border-box;margin-top:5px;background:#0f0709;color:#fff;border:1px solid #ef444444;border-radius:6px;padding:4px 6px;font-size:11px;">
        <input id="rs-pk" value="${cfg.bridgeKey}" placeholder="${tr("sync_key")}" style="width:100%;box-sizing:border-box;margin-top:4px;background:#0f0709;color:#fff;border:1px solid #ef444444;border-radius:6px;padding:4px 6px;font-size:11px;">
      </details>
    `;

    root.querySelector("#rs-min").onclick = () => { cfg.minimized = true; saveCfg(); render(); };
    root.querySelector("#rs-lang").onclick = () => { cfg.lang = cfg.lang === "tr" ? "en" : "tr"; saveCfg(); render(); };
    root.querySelector("#rs-run").onclick = toggleRun;
    root.querySelector("#rs-wl").onclick = () => applyWakeLock(!cfg.wakelock);
    ["hunt", "battle", "owo", "pray", "curse"].forEach((k) => {
      root.querySelector("#rs-" + k).onchange = (e) => { cfg[k] = e.target.checked; saveCfg(); queue = buildQueue(); };
    });
    root.querySelector("#rs-pfx").onchange = (e) => { cfg.prefix = e.target.value.trim() || "owo"; saveCfg(); };
    root.querySelector("#rs-min-s").onchange = (e) => { cfg.minSec = Number(e.target.value) || 16; saveCfg(); };
    root.querySelector("#rs-max-s").onchange = (e) => { cfg.maxSec = Number(e.target.value) || 22; saveCfg(); };
    root.querySelector("#rs-tgt").onchange = (e) => { cfg.target = e.target.value.trim(); saveCfg(); };
    root.querySelector("#rs-pu").onchange = (e) => { cfg.panelUrl = e.target.value.trim(); saveCfg(); };
    root.querySelector("#rs-pk").onchange = (e) => { cfg.bridgeKey = e.target.value.trim(); saveCfg(); };
  }

  render();
  if (cfg.wakelock) applyWakeLock(true);
})();
