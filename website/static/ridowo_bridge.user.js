// ==UserScript==
// @name         ridOWO Standalone (Full Browser Module)
// @namespace    https://github.com/RID1-YILMAZ/ridOWO
// @version      2.1.0
// @description  Tam teşkil tarayıcı ridOWO: API+DOM, TR/EN, tüm komutlar, CF/Slots Martingale, Captcha, Wake-Lock, Web senkron.
// @author       ridOWO
// @match        https://discord.com/*
// @match        https://ptb.discord.com/*
// @match        https://canary.discord.com/*
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_xmlhttpRequest
// @grant        GM_registerMenuCommand
// @grant        unsafeWindow
// @connect      *
// @run-at       document-start
// ==/UserScript==
(function () {
  "use strict";
  const DEFAULT_PANEL = "";
  const DEFAULT_KEY = "";
  const DEFAULT_LANG = "tr";
  const FALLBACK_RELAY_URL = "https://ridowo-relay.yilmazridvan010.workers.dev";
  const OWO_BOT_ID = "408785106942164992";
  let capturedToken = "";
  const pageWin = typeof unsafeWindow !== "undefined" ? unsafeWindow : window;
  const saveToken = (t) => {
    if (typeof t !== "string") return;
    const c = t.replace(/^["']|["']$/g, "").trim();
    if (c.length >= 20 && !c.startsWith("Bot ") && !c.startsWith("Bearer ")) capturedToken = c;
  };
  try {
    const o = pageWin.XMLHttpRequest && pageWin.XMLHttpRequest.prototype.setRequestHeader;
    if (o && !pageWin.__ridowoXhr) {
      pageWin.__ridowoXhr = true;
      pageWin.XMLHttpRequest.prototype.setRequestHeader = function (k, v) {
        try { if (String(k).toLowerCase() === "authorization") saveToken(String(v)); } catch (e) {}
        return o.apply(this, arguments);
      };
    }
  } catch (e) {}
  try {
    const f = pageWin.fetch;
    if (f && !pageWin.__ridowoFetch) {
      pageWin.__ridowoFetch = true;
      pageWin.fetch = function (i, init) {
        try {
          const h = init && init.headers;
          if (h) {
            if (typeof h.get === "function") saveToken(h.get("Authorization") || h.get("authorization") || "");
            else if (Array.isArray(h)) h.forEach(([k, v]) => String(k).toLowerCase() === "authorization" && saveToken(String(v)));
            else if (typeof h === "object") Object.keys(h).forEach((k) => k.toLowerCase() === "authorization" && saveToken(String(h[k])));
          }
        } catch (e) {}
        return f.apply(this, arguments);
      };
    }
  } catch (e) {}
  function getToken() {
    if (capturedToken) return capturedToken;
    try {
      const ifr = document.createElement("iframe"); ifr.style.display = "none";
      document.documentElement.appendChild(ifr);
      saveToken(ifr.contentWindow && ifr.contentWindow.localStorage && ifr.contentWindow.localStorage.getItem("token"));
      ifr.remove();
    } catch (e) {}
    try { if (!capturedToken) saveToken(window.localStorage && window.localStorage.getItem("token")); } catch (e) {}
    return capturedToken;
  }
  const I18N = {
    tr: { title:"ridOWO", tab_run:"Ana", tab_cmd:"Komut", tab_gamble:"Kumar", tab_web:"Web/Ayar", start:"▶ Başlat", stop:"⏹ Durdur", resume:"Devam Et", running:"Çalışıyor", stopped:"Durduruldu", paused_remote:"Panelden Uyutuldu", captcha:"CAPTCHA! Duraklatıldı.", wake_off:"🔇 Wake", wake_on:"🔊 Wake", sent:"Gön", wins:"K", losses:"Y", net:"Net", last:"Son", mode_auto:"Oto (API→DOM)", mode_api:"Sadece API", mode_dom:"Sadece DOM", no_channel:"Önce bir kanal aç.", no_box:"Mesaj kutusu bulunamadı.", api_ok:"API Aktif", api_wait:"Token bekleniyor", api_err:"API Hatası", token_label:"Oturum", prefix:"Prefix", send_mode:"Gönderim", hunt:"Hunt (h)", battle:"Battle (b)", owo:"OwO", pray:"Pray", curse:"Curse", daily:"Daily (24sa)", cookie:"Cookie", lottery:"Lottery", sell:"Auto Sell", hb:"Huntbot", quest:"Quest", target:"Hedef ID / @", sell_every:"Sell (dk)", lottery_amt:"Lot miktar", custom_cmd:"Özel komut", custom_every:"Özel (dk)", cf_on:"Coinflip (cf) Oto", cf_base:"Başlangıç", cf_max:"Max bet", cf_mult:"Çarpan", cf_side:"Yön", cf_every:"Aralık (sn)", slots_on:"Slots (s) Oto", web_title:"Web Panel Senkronu", panel_url:"Panel URL", bridge_key:"Bridge Key", save:"Kaydet", saved:"Kaydedildi", open_panel:"Web Paneli Aç", sync_off:"Kapalı", sync_on:"Bağlı", sync_err:"Hata", export_cfg:"Dışa", import_cfg:"İçe", reset_stats:"Sıfırla", quick:"Hızlı", menu_toggle:"Başlat / Durdur", menu_lang:"Dil (TR/EN)" },
    en: { title:"ridOWO", tab_run:"Run", tab_cmd:"Cmds", tab_gamble:"Gamble", tab_web:"Web/Cfg", start:"▶ Start", stop:"⏹ Stop", resume:"Resume", running:"Running", stopped:"Stopped", paused_remote:"Sleeping (Panel)", captcha:"CAPTCHA! Paused.", wake_off:"🔇 Wake", wake_on:"🔊 Wake", sent:"Sent", wins:"W", losses:"L", net:"Net", last:"Last", mode_auto:"Auto (API→DOM)", mode_api:"API Only", mode_dom:"DOM Only", no_channel:"Open a channel first.", no_box:"Message box not found.", api_ok:"API Ready", api_wait:"Waiting token", api_err:"API Error", token_label:"Session", prefix:"Prefix", send_mode:"Send mode", hunt:"Hunt (h)", battle:"Battle (b)", owo:"OwO", pray:"Pray", curse:"Curse", daily:"Daily (24h)", cookie:"Cookie", lottery:"Lottery", sell:"Auto Sell", hb:"Huntbot", quest:"Quest", target:"Target ID / @", sell_every:"Sell (min)", lottery_amt:"Lot amount", custom_cmd:"Custom cmd", custom_every:"Custom (min)", cf_on:"Coinflip (cf) Auto", cf_base:"Base bet", cf_max:"Max bet", cf_mult:"Multiplier", cf_side:"Side", cf_every:"Interval (s)", slots_on:"Slots (s) Auto", web_title:"Web Panel Sync", panel_url:"Panel URL", bridge_key:"Bridge Key", save:"Save", saved:"Saved", open_panel:"Open Panel", sync_off:"Off", sync_on:"Synced", sync_err:"Error", export_cfg:"Export", import_cfg:"Import", reset_stats:"Reset", quick:"Quick", menu_toggle:"Start / Stop", menu_lang:"Lang (TR/EN)" }
  };
  const DEF = { lang:DEFAULT_LANG||"tr", prefix:"owo", sendMode:"auto", minSec:16, maxSec:23, wakelock:false, minimized:false, tab:"run", hunt:true, battle:true, owo:true, pray:false, curse:false, daily:false, cookie:false, lottery:false, sell:false, hb:false, quest:false, target:"", sellMin:15, lotteryAmt:250, customCmd:"", customMin:10, cfOn:false, cfBase:100, cfMax:50000, cfMult:2, cfSide:"r", cfSec:18, slotsOn:false, slotsBet:100, panelUrl:DEFAULT_PANEL||"", bridgeKey:DEFAULT_KEY||"" };
  let cfg = Object.assign({}, DEF, GM_getValue("ridowo_standalone_v21", null) || GM_getValue("ridowo_standalone_cfg", {}));
  if (DEFAULT_PANEL && !cfg.panelUrl) cfg.panelUrl = DEFAULT_PANEL;
  if (DEFAULT_KEY && !cfg.bridgeKey) cfg.bridgeKey = DEFAULT_KEY;
  if (!I18N[cfg.lang]) cfg.lang = "tr";
  const t = (k) => (I18N[cfg.lang] && I18N[cfg.lang][k]) || I18N.en[k] || k;
  const saveCfg = () => GM_setValue("ridowo_standalone_v21", cfg);
  let running=false, remoteSleep=false, captchaHit=false, loopTimer=null, cfTimer=null, syncTimer=null, msgPollTimer=null;
  let lastSeenMsgId="", sentCount=0, cfWins=0, cfLosses=0, cfNet=0, currentCfBet=Math.max(1,Number(cfg.cfBase)||100);
  let lastStatus="—", lastMethod="", syncStatus="off", queue=[], audioCtx=null, uiRoot=null;
  const lastRunAt = { daily:0, sell:0, lottery:0, cookie:0, hb:0, quest:0, custom:0 };
  const getCh = () => (location.pathname.match(/\/channels\/(?:@me|\d+)\/(\d+)/) || [])[1] || "";
  const esc = (s) => String(s==null?"":s).replace(/[&<>"']/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  function applyWakeLock(on) {
    cfg.wakelock = !!on; saveCfg();
    try {
      if (cfg.wakelock) {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!audioCtx && AC) { audioCtx = new AC(); const o = audioCtx.createOscillator(), g = audioCtx.createGain(); g.gain.value = 0.0001; o.frequency.value = 20; o.connect(g); g.connect(audioCtx.destination); o.start(); }
        if (audioCtx && audioCtx.state === "suspended") audioCtx.resume();
        if (navigator.wakeLock && navigator.wakeLock.request) navigator.wakeLock.request("screen").catch(() => {});
      } else if (audioCtx && audioCtx.state === "running") audioCtx.suspend();
    } catch (e) {}
    render();
  }
  function beep() { try { const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return; const c = new AC(), o = c.createOscillator(), g = c.createGain(); g.gain.value = 0.18; o.frequency.value = 880; o.connect(g); g.connect(c.destination); o.start(); setTimeout(() => { o.stop(); c.close(); }, 400); } catch (e) {} }
  const nonce = () => String(BigInt(Date.now() - 1420070400000) << 22n);
  async function sendAPI(ch, content) {
    const tok = getToken(); if (!tok) return { ok:false, reason:"no_token" };
    try {
      const r = await fetch(`https://discord.com/api/v9/channels/${ch}/messages`, { method:"POST", headers:{"Authorization":tok,"Content-Type":"application/json"}, body:JSON.stringify({content, nonce:nonce(), tts:false}) });
      return r.ok ? { ok:true } : { ok:false, reason:`HTTP ${r.status}` };
    } catch (e) { return { ok:false, reason:String(e.message||e) }; }
  }
  function findBox() {
    for (const s of ['div[role="textbox"][data-slate-editor="true"]','div[role="textbox"][contenteditable="true"]','[class*="slateTextArea"] div[contenteditable="true"]','[class*="channelTextArea"] div[contenteditable="true"]','[class*="channelTextArea"] textarea','textarea[placeholder*="Message"]','textarea[placeholder*="Mesaj"]','main div[contenteditable="true"]']) {
      for (const el of document.querySelectorAll(s)) { const r = el.getBoundingClientRect(); if (r.width > 40 && r.height > 12) return el; }
    }
    return null;
  }
  function sendDOM(content) {
    const box = findBox(); if (!box) return false;
    try {
      box.focus();
      if (box.tagName === "TEXTAREA" || box.tagName === "INPUT") {
        const set = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, "value")?.set;
        if (set) set.call(box, content); else box.value = content;
        box.dispatchEvent(new Event("input", { bubbles:true }));
      } else {
        const dt = new DataTransfer(); dt.setData("text/plain", content);
        if (box.dispatchEvent(new ClipboardEvent("paste", { clipboardData:dt, bubbles:true, cancelable:true }))) {
          document.execCommand("selectAll", false, null); document.execCommand("insertText", false, content);
        }
      }
      setTimeout(() => ["keydown","keypress","keyup"].forEach((ty) => box.dispatchEvent(new KeyboardEvent(ty, { key:"Enter", code:"Enter", keyCode:13, which:13, bubbles:true, cancelable:true }))), 140);
      return true;
    } catch (e) { return false; }
  }
  async function sendCmd(content) {
    const ch = getCh(); if (!ch) { lastStatus = t("no_channel"); render(); return false; }
    if (cfg.sendMode !== "dom") {
      const a = await sendAPI(ch, content);
      if (a.ok) { sentCount++; lastMethod="API"; lastStatus=content; pushHB(content,false); render(); return true; }
      if (cfg.sendMode === "api") { lastMethod="API!"; lastStatus=a.reason==="no_token"?t("api_wait"):`${t("api_err")}: ${a.reason}`; render(); return false; }
    }
    if (sendDOM(content)) { sentCount++; lastMethod="DOM"; lastStatus=content; pushHB(content,false); render(); return true; }
    lastMethod="ERR"; lastStatus=t("no_box"); render(); return false;
  }
  const isCap = (s) => { s=(s||"").toLowerCase(); return s.includes("please complete your captcha")||s.includes("are you a real human")||s.includes("verify that you are human")||s.includes("please dm me with only the following"); };
  function hitCap(d) { if (captchaHit) return; running=false; captchaHit=true; clearTimers(); lastStatus=t("captcha"); beep(); pushHB(d||t("captcha"),true); render(); }
  function onOwoMsg(m) {
    const txt = (m.content||"") + " " + (m.embeds||[]).map((e)=>`${e.title||""} ${e.description||""}`).join(" ");
    if (isCap(txt)) return hitCap("CAPTCHA: " + (m.content||"").slice(0,120));
    const low = txt.toLowerCase();
    if (cfg.cfOn && (low.includes("flipped")||low.includes("spent"))) {
      if (low.includes("you won")) { const w=txt.replace(/,/g,"").match(/won\s+(\d+)/i); cfWins++; cfNet+=Math.max(0,(w?Number(w[1]):currentCfBet)-currentCfBet); currentCfBet=Math.max(1,Number(cfg.cfBase)||100); render(); }
      else if (low.includes("you lost")) { cfLosses++; cfNet-=currentCfBet; const nx=Math.floor(currentCfBet*Math.max(1,Number(cfg.cfMult)||2)); currentCfBet=nx>Math.max(1,Number(cfg.cfMax)||50000)?Math.max(1,Number(cfg.cfBase)||100):nx; render(); }
    }
  }
  async function pollMsgs() {
    if (!running) return;
    if (isCap(document.body && document.body.innerText)) return hitCap(t("captcha"));
    const ch=getCh(), tok=getToken(); if (!ch||!tok) return;
    try {
      const r = await fetch(`https://discord.com/api/v9/channels/${ch}/messages?limit=8`, { headers:{"Authorization":tok} });
      if (!r.ok) return;
      for (const m of (await r.json()).slice().reverse()) {
        if (!m||!m.id||(lastSeenMsgId&&BigInt(m.id)<=BigInt(lastSeenMsgId))) continue;
        lastSeenMsgId=m.id; if (m.author&&m.author.id===OWO_BOT_ID) onOwoMsg(m);
      }
    } catch (e) {}
  }
  function pushHB(logText, isC) {
    const base=(cfg.panelUrl||"").trim().replace(/\/+$/,""), key=(cfg.bridgeKey||"").trim();
    if (!base||!key) { syncStatus="off"; return; }
    try {
      GM_xmlhttpRequest({ method:"POST", url:base+"/api/bridge/heartbeat", headers:{"Content-Type":"application/json","X-Bridge-Key":key}, timeout:6000,
        data:JSON.stringify({channel_id:getCh(),source:"tampermonkey-v2.1",lang:cfg.lang,log:logText||"",captcha:!!isC,stats:{sent:sentCount,cf_wins:cfWins,cf_losses:cfLosses,cf_net:cfNet}}),
        onload:(r)=>{ if(r.status>=200&&r.status<300){syncStatus="ok";try{const d=JSON.parse(r.responseText||"{}");if(d.state&&typeof d.state.sleep==="boolean")remoteSleep=d.state.sleep;}catch(e){}}else syncStatus="err"; render(); },
        onerror:()=>{syncStatus="err";render();}
      });
    } catch (e) { syncStatus="err"; }
  }
  function buildQ() {
    const p=(cfg.prefix||"owo").trim(), tg=(cfg.target||"").trim(), n=Date.now(), q=[];
    if(cfg.hunt)q.push(`${p} h`); if(cfg.battle)q.push(`${p} b`); if(cfg.owo)q.push(p);
    if(cfg.pray)q.push(tg?`${p} pray ${tg}`:`${p} pray`); if(cfg.curse)q.push(tg?`${p} curse ${tg}`:`${p} curse`);
    if(cfg.daily&&n-lastRunAt.daily>86400e3){q.push(`${p} daily`);lastRunAt.daily=n;}
    if(cfg.cookie&&n-lastRunAt.cookie>86400e3){q.push(tg?`${p} cookie ${tg}`:`${p} cookie`);lastRunAt.cookie=n;}
    if(cfg.lottery&&n-lastRunAt.lottery>86400e3){q.push(`${p} lottery ${Math.max(1,Number(cfg.lotteryAmt)||250)}`);lastRunAt.lottery=n;}
    if(cfg.sell&&n-lastRunAt.sell>Math.max(2,Number(cfg.sellMin)||15)*6e4){q.push(`${p} sell all`);lastRunAt.sell=n;}
    if(cfg.hb&&n-lastRunAt.hb>30*6e4){q.push(`${p} hb`);lastRunAt.hb=n;}
    if(cfg.quest&&n-lastRunAt.quest>60*6e4){q.push(`${p} q`);lastRunAt.quest=n;}
    if(cfg.customCmd&&cfg.customCmd.trim()&&n-lastRunAt.custom>Math.max(1,Number(cfg.customMin)||10)*6e4){q.push(cfg.customCmd.trim());lastRunAt.custom=n;}
    if(cfg.slotsOn)q.push(`${p} slots ${Math.max(1,Number(cfg.slotsBet)||100)}`);
    return q;
  }
  const dly = (a,b)=>{a=Math.max(5,Number(a)||16);b=Math.max(a,Number(b)||23);return(a+Math.random()*(b-a))*1000;};
  function clearTimers(){if(loopTimer)clearTimeout(loopTimer);if(cfTimer)clearTimeout(cfTimer);if(msgPollTimer)clearInterval(msgPollTimer);loopTimer=cfTimer=msgPollTimer=null;}
  async function mainTick(){if(!running)return;if(remoteSleep){lastStatus=t("paused_remote");render();loopTimer=setTimeout(mainTick,6000);return;}if(!queue.length)queue=buildQ();if(queue.length)await sendCmd(queue.shift());loopTimer=setTimeout(mainTick,dly(cfg.minSec,cfg.maxSec));}
  async function cfTick(){if(!running||!cfg.cfOn)return;if(!remoteSleep){const s=cfg.cfSide==="h"?"h":cfg.cfSide==="t"?"t":(Math.random()<0.5?"h":"t");await sendCmd(`${(cfg.prefix||"owo").trim()} cf ${currentCfBet} ${s}`);}cfTimer=setTimeout(cfTick,dly(Math.max(15,Number(cfg.cfSec)||18),Math.max(18,(Number(cfg.cfSec)||18)+6)));}
  function toggleRun(){if(running){running=false;clearTimers();}else{captchaHit=false;running=true;queue=buildQ();if(cfg.wakelock)applyWakeLock(true);mainTick();if(cfg.cfOn)cfTimer=setTimeout(cfTick,4000);msgPollTimer=setInterval(pollMsgs,4500);}render();}
  function render(){
    if(!document.body)return;
    if(!uiRoot){uiRoot=document.createElement("div");uiRoot.id="ridowo-standalone-root";document.body.appendChild(uiRoot);}
    const tokOk=!!getToken(), dot=captchaHit?"#ef4444":(running?(remoteSleep?"#f59e0b":"#22c55e"):"#9ca3af");
    const st=captchaHit?t("captcha"):(running?(remoteSleep?t("paused_remote"):t("running")):t("stopped"));
    const sb=syncStatus==="ok"?`🟢 ${t("sync_on")}`:(syncStatus==="err"?`🔴 ${t("sync_err")}`:`⚪ ${t("sync_off")}`);
    if(cfg.minimized){
      uiRoot.innerHTML=`<div style="position:fixed;right:12px;bottom:78px;z-index:2147483647;display:flex;align-items:center;gap:6px;background:#14090c;border:1px solid #5b2131;border-radius:999px;padding:7px 12px;color:#fff;font:600 12px system-ui;box-shadow:0 8px 24px rgba(0,0,0,.5)"><span style="width:9px;height:9px;border-radius:50%;background:${dot}"></span><button id="ro-ex" style="all:unset;cursor:pointer;font-weight:700;color:#fbbf24">ridOWO</button><button id="ro-qt" style="all:unset;cursor:pointer;padding:2px 6px;border-radius:6px;background:${running?"#dc2626":"#16a34a"};font-size:11px">${running?"■":"▶"}</button></div>`;
      uiRoot.querySelector("#ro-ex").onclick=()=>{cfg.minimized=false;saveCfg();render();}; uiRoot.querySelector("#ro-qt").onclick=toggleRun; return;
    }
    const tb=(id,lb)=>`<button data-tab="${id}" style="flex:1;padding:6px 4px;border:0;border-bottom:2px solid ${cfg.tab===id?"#fbbf24":"transparent"};background:${cfg.tab===id?"#2a1218":"transparent"};color:${cfg.tab===id?"#fbbf24":"#b89da3"};font:600 11px system-ui;cursor:pointer">${lb}</button>`;
    const ck=(id,lb,v)=>`<label style="display:flex;align-items:center;gap:6px;font-size:11px;cursor:pointer;color:#f3e8ea"><input type="checkbox" data-cfg="${id}" ${v?"checked":""} style="accent-color:#dc2626"> ${lb}</label>`;
    const inp="width:100%;box-sizing:border-box;padding:5px;border-radius:6px;border:1px solid #4a1e2a;background:#0e0608;color:#fff;font-size:11px";
    let body="";
    if(cfg.tab==="run") body=`<div style="display:flex;gap:6px;margin-bottom:8px"><button id="ro-tg" style="flex:1;padding:9px;border:0;border-radius:9px;background:${running?"#dc2626":"#16a34a"};color:#fff;font:700 12px system-ui;cursor:pointer">${captchaHit?t("resume"):(running?t("stop"):t("start"))}</button><button id="ro-wk" style="padding:9px 10px;border:1px solid #4a1e2a;border-radius:9px;background:${cfg.wakelock?"#7c2d12":"#221015"};color:#fde68a;font:600 11px system-ui;cursor:pointer">${cfg.wakelock?t("wake_on"):t("wake_off")}</button></div><div style="display:grid;grid-template-columns:repeat(4,1fr);gap:4px;margin-bottom:8px;text-align:center"><div style="background:#0e0608;border:1px solid #35141e;border-radius:7px;padding:5px 2px"><div style="font-size:9px;color:#b89da3">${t("sent")}</div><div style="font-size:12px;font-weight:700">${sentCount}</div></div><div style="background:#0e0608;border:1px solid #35141e;border-radius:7px;padding:5px 2px"><div style="font-size:9px;color:#b89da3">${t("wins")}</div><div style="font-size:12px;font-weight:700;color:#4ade80">${cfWins}</div></div><div style="background:#0e0608;border:1px solid #35141e;border-radius:7px;padding:5px 2px"><div style="font-size:9px;color:#b89da3">${t("losses")}</div><div style="font-size:12px;font-weight:700;color:#f87171">${cfLosses}</div></div><div style="background:#0e0608;border:1px solid #35141e;border-radius:7px;padding:5px 2px"><div style="font-size:9px;color:#b89da3">${t("net")}</div><div style="font-size:12px;font-weight:700;color:${cfNet>=0?"#fbbf24":"#f87171"}">${cfNet}</div></div></div><div style="font-size:10px;color:#c9a9b0;margin-bottom:6px">${t("token_label")}: <b style="color:${tokOk?"#4ade80":"#fbbf24"}">${tokOk?t("api_ok"):t("api_wait")}</b> ${lastMethod?`· [${esc(lastMethod)}]`:""}<br>${t("last")}: <span style="color:#fff">${esc(lastStatus)}</span></div><div style="display:grid;grid-template-columns:repeat(4,1fr);gap:4px">${["cash","zoo","inv","daily"].map((q)=>`<button data-q="${q}" style="padding:6px 2px;border:1px solid #4a1e2a;border-radius:7px;background:#221015;color:#fff;font:600 10px system-ui;cursor:pointer">${q}</button>`).join("")}</div>`;
    else if(cfg.tab==="cmd") body=`<div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:8px">${ck("hunt",t("hunt"),cfg.hunt)}${ck("battle",t("battle"),cfg.battle)}${ck("owo",t("owo"),cfg.owo)}${ck("pray",t("pray"),cfg.pray)}${ck("curse",t("curse"),cfg.curse)}${ck("daily",t("daily"),cfg.daily)}${ck("cookie",t("cookie"),cfg.cookie)}${ck("lottery",t("lottery"),cfg.lottery)}${ck("sell",t("sell"),cfg.sell)}${ck("hb",t("hb"),cfg.hb)}${ck("quest",t("quest"),cfg.quest)}</div><input data-ct="target" value="${esc(cfg.target)}" placeholder="${t("target")}" style="${inp};margin-bottom:5px"><div style="display:grid;grid-template-columns:1fr 1fr;gap:5px;margin-bottom:5px"><label style="font-size:9px;color:#b89da3">${t("sell_every")}<input type="number" data-cn="sellMin" value="${cfg.sellMin}" style="${inp}"></label><label style="font-size:9px;color:#b89da3">${t("lottery_amt")}<input type="number" data-cn="lotteryAmt" value="${cfg.lotteryAmt}" style="${inp}"></label></div><div style="display:grid;grid-template-columns:2fr 1fr;gap:5px"><input data-ct="customCmd" value="${esc(cfg.customCmd)}" placeholder="${t("custom_cmd")}" style="${inp}"><input type="number" data-cn="customMin" value="${cfg.customMin}" style="${inp}"></div>`;
    else if(cfg.tab==="gamble") body=`<div style="margin-bottom:6px">${ck("cfOn",t("cf_on"),cfg.cfOn)}</div><div style="display:grid;grid-template-columns:1fr 1fr;gap:5px;margin-bottom:6px"><label style="font-size:9px;color:#b89da3">${t("cf_base")}<input type="number" data-cn="cfBase" value="${cfg.cfBase}" style="${inp}"></label><label style="font-size:9px;color:#b89da3">${t("cf_max")}<input type="number" data-cn="cfMax" value="${cfg.cfMax}" style="${inp}"></label><label style="font-size:9px;color:#b89da3">${t("cf_mult")}<input type="number" step="0.1" data-cn="cfMult" value="${cfg.cfMult}" style="${inp}"></label><label style="font-size:9px;color:#b89da3">${t("cf_every")}<input type="number" data-cn="cfSec" value="${cfg.cfSec}" style="${inp}"></label></div><div style="display:grid;grid-template-columns:1fr 1fr;gap:5px;margin-bottom:8px"><label style="font-size:9px;color:#b89da3">${t("cf_side")}<select data-cs="cfSide" style="${inp}"><option value="r" ${cfg.cfSide==="r"?"selected":""}>Random</option><option value="h" ${cfg.cfSide==="h"?"selected":""}>h</option><option value="t" ${cfg.cfSide==="t"?"selected":""}>t</option></select></label><div style="font-size:10px;color:#fbbf24;display:flex;align-items:flex-end;padding-bottom:6px">Bet: ${currentCfBet}</div></div><div style="display:flex;align-items:center;gap:8px;border-top:1px solid #35141e;padding-top:7px">${ck("slotsOn",t("slots_on"),cfg.slotsOn)}<input type="number" data-cn="slotsBet" value="${cfg.slotsBet}" style="width:80px;padding:4px;border-radius:6px;border:1px solid #4a1e2a;background:#0e0608;color:#fff;font-size:11px"></div>`;
    else body=`<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:5px;margin-bottom:6px"><label style="font-size:9px;color:#b89da3">${t("prefix")}<input data-ct="prefix" value="${esc(cfg.prefix)}" style="${inp}"></label><label style="font-size:9px;color:#b89da3">Min<input type="number" data-cn="minSec" value="${cfg.minSec}" style="${inp}"></label><label style="font-size:9px;color:#b89da3">Max<input type="number" data-cn="maxSec" value="${cfg.maxSec}" style="${inp}"></label></div><select data-cs="sendMode" style="${inp};margin-bottom:7px"><option value="auto" ${cfg.sendMode==="auto"?"selected":""}>${t("mode_auto")}</option><option value="api" ${cfg.sendMode==="api"?"selected":""}>${t("mode_api")}</option><option value="dom" ${cfg.sendMode==="dom"?"selected":""}>${t("mode_dom")}</option></select><div style="border-top:1px solid #35141e;padding-top:6px;margin-bottom:6px"><div style="display:flex;justify-content:space-between;font-size:10px;color:#fbbf24;margin-bottom:4px"><span>${t("web_title")}</span><span>${sb}</span></div><input id="ro-pu" value="${esc(cfg.panelUrl)}" placeholder="${t("panel_url")}" style="${inp};margin-bottom:4px"><input id="ro-pk" value="${esc(cfg.bridgeKey)}" placeholder="${t("bridge_key")}" style="${inp};margin-bottom:5px"><div style="display:flex;gap:5px"><button id="ro-ps" style="flex:1;padding:6px;border:0;border-radius:6px;background:#3b1620;color:#fff;font:600 11px system-ui;cursor:pointer">${t("save")}</button><button id="ro-po" style="flex:1;padding:6px;border:0;border-radius:6px;background:#dc2626;color:#fff;font:600 11px system-ui;cursor:pointer">${t("open_panel")}</button></div></div><div style="display:flex;gap:4px"><button id="ro-ex2" style="flex:1;padding:5px;border:1px solid #4a1e2a;border-radius:6px;background:#221015;color:#fff;font:600 10px system-ui;cursor:pointer">${t("export_cfg")}</button><button id="ro-im2" style="flex:1;padding:5px;border:1px solid #4a1e2a;border-radius:6px;background:#221015;color:#fff;font:600 10px system-ui;cursor:pointer">${t("import_cfg")}</button><button id="ro-rs2" style="flex:1;padding:5px;border:1px solid #4a1e2a;border-radius:6px;background:#221015;color:#fca5a5;font:600 10px system-ui;cursor:pointer">${t("reset_stats")}</button></div>`;
    uiRoot.innerHTML=`<div style="position:fixed;right:10px;bottom:76px;width:280px;max-width:calc(100vw - 20px);z-index:2147483647;background:#14090c;border:1px solid #5b2131;border-radius:14px;color:#f5ecee;font-family:system-ui,sans-serif;box-shadow:0 12px 32px rgba(0,0,0,.6);overflow:hidden"><div style="display:flex;align-items:center;justify-content:space-between;padding:8px 10px;background:#1f0d12;border-bottom:1px solid #3d1823"><div style="display:flex;align-items:center;gap:6px"><span style="width:9px;height:9px;border-radius:50%;background:${dot}"></span><b style="color:#fbbf24;font-size:12px">${t("title")} v2.1</b><span style="font-size:10px;color:#c9a9b0">${esc(st.slice(0,18))}</span></div><div style="display:flex;gap:4px"><button id="ro-ln" style="all:unset;cursor:pointer;padding:2px 6px;border-radius:5px;background:#351620;font-size:10px;color:#fde68a">${cfg.lang.toUpperCase()}</button><button id="ro-mn" style="all:unset;cursor:pointer;padding:2px 6px;border-radius:5px;background:#351620;font-size:11px;color:#fff">—</button></div></div><div style="display:flex;border-bottom:1px solid #35141e;background:#1a0b0f">${tb("run",t("tab_run"))}${tb("cmd",t("tab_cmd"))}${tb("gamble",t("tab_gamble"))}${tb("web",t("tab_web"))}</div><div style="padding:10px;max-height:52vh;overflow-y:auto">${body}</div></div>`;
    uiRoot.querySelector("#ro-mn").onclick=()=>{cfg.minimized=true;saveCfg();render();};
    uiRoot.querySelector("#ro-ln").onclick=()=>{cfg.lang=cfg.lang==="tr"?"en":"tr";saveCfg();render();};
    uiRoot.querySelectorAll("[data-tab]").forEach((b)=>b.onclick=()=>{cfg.tab=b.dataset.tab;saveCfg();render();});
    const tg=uiRoot.querySelector("#ro-tg");if(tg)tg.onclick=toggleRun;
    const wk=uiRoot.querySelector("#ro-wk");if(wk)wk.onclick=()=>applyWakeLock(!cfg.wakelock);
    uiRoot.querySelectorAll("[data-q]").forEach((b)=>b.onclick=()=>sendCmd(`${(cfg.prefix||"owo").trim()} ${b.dataset.q}`));
    uiRoot.querySelectorAll("[data-cfg]").forEach((e)=>e.onchange=()=>{cfg[e.dataset.cfg]=e.checked;saveCfg();if(e.dataset.cfg==="cfOn"&&running){if(cfTimer)clearTimeout(cfTimer);if(cfg.cfOn)cfTimer=setTimeout(cfTick,3000);}queue=[];});
    uiRoot.querySelectorAll("[data-ct]").forEach((e)=>e.oninput=()=>{cfg[e.dataset.ct]=e.value;saveCfg();queue=[];});
    uiRoot.querySelectorAll("[data-cn]").forEach((e)=>e.onchange=()=>{cfg[e.dataset.cn]=Number(e.value)||0;if(e.dataset.cn==="cfBase")currentCfBet=Math.max(1,cfg.cfBase);saveCfg();queue=[];});
    uiRoot.querySelectorAll("[data-cs]").forEach((e)=>e.onchange=()=>{cfg[e.dataset.cs]=e.value;saveCfg();});
    const ps=uiRoot.querySelector("#ro-ps");if(ps)ps.onclick=()=>{cfg.panelUrl=uiRoot.querySelector("#ro-pu").value.trim().replace(/\/+$/,"");cfg.bridgeKey=uiRoot.querySelector("#ro-pk").value.trim();saveCfg();lastStatus=t("saved");pushHB("Tampermonkey v2.1 synced",false);render();};
    const po=uiRoot.querySelector("#ro-po");if(po)po.onclick=()=>window.open((cfg.panelUrl||"").trim()||FALLBACK_RELAY_URL,"_blank","noopener");
    const ex2=uiRoot.querySelector("#ro-ex2");if(ex2)ex2.onclick=()=>prompt("JSON:",JSON.stringify(cfg));
    const im2=uiRoot.querySelector("#ro-im2");if(im2)im2.onclick=()=>{const r=prompt("JSON:");if(!r)return;try{cfg=Object.assign({},DEF,JSON.parse(r));saveCfg();render();}catch(e){alert("Invalid JSON");}};
    const rs2=uiRoot.querySelector("#ro-rs2");if(rs2)rs2.onclick=()=>{sentCount=cfWins=cfLosses=cfNet=0;currentCfBet=Math.max(1,Number(cfg.cfBase)||100);render();};
  }
  try{GM_registerMenuCommand(t("menu_toggle"),toggleRun);GM_registerMenuCommand(t("menu_lang"),()=>{cfg.lang=cfg.lang==="tr"?"en":"tr";saveCfg();render();});}catch(e){}
  function init(){if(!document.body)return setTimeout(init,500);getToken();syncTimer=setInterval(()=>{(cfg.panelUrl&&cfg.bridgeKey)?pushHB("",captchaHit):(syncStatus="off");},15000);render();const tc=setInterval(()=>{if(getToken()){clearInterval(tc);render();}},2000);setTimeout(()=>clearInterval(tc),60000);}
  document.readyState==="loading"?document.addEventListener("DOMContentLoaded",init):init();
})();
