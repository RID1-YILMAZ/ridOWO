// ==UserScript==
// @name         ridOWO Web Engine (Zero-Termux)
// @namespace    https://github.com/RID1-YILMAZ/ridOWO
// @version      3.0.0
// @description  Termuxsuz web panel <-> Discord gercek zamanli ridOWO motoru.
// @author       ridOWO
// @match        https://discord.com/*
// @match        https://ptb.discord.com/*
// @match        https://canary.discord.com/*
// @match        https://ridowo-relay.yilmazridvan010.workers.dev/*
// @match        https://ridowo.tasarliyo.com.tr/*
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_addValueChangeListener
// @grant        GM_registerMenuCommand
// @grant        unsafeWindow
// @run-at       document-start
// ==/UserScript==
(function () {
  "use strict";
  const HOST = location.hostname;
  const IS_DISCORD = HOST.endsWith("discord.com");
  const IS_PANEL = HOST.includes("workers.dev") || HOST.includes("tasarliyo.com.tr");
  const OWO_BOT_ID = "408785106942164992";
  const K_CFG = "ridowo_v3_cfg", K_STATE = "ridowo_v3_state", K_CMD = "ridowo_v3_cmd", K_LOGS = "ridowo_v3_logs";
  const DEF_CFG = { lang:"tr", prefix:"owo", channelId:"", sendMode:"auto", minSec:16, maxSec:23, wakelock:false, hunt:true, battle:true, owo:true, pray:false, curse:false, daily:false, cookie:false, lottery:false, sell:false, hb:false, quest:false, target:"", sellMin:15, lotteryAmt:250, customCmd:"", customMin:10, cfOn:false, cfBase:100, cfMax:50000, cfMult:2, cfSide:"r", cfSec:18, slotsOn:false, slotsBet:100 };
  const getCfg = () => Object.assign({}, DEF_CFG, GM_getValue(K_CFG, {}));
  const setCfg = (c) => GM_setValue(K_CFG, Object.assign({}, DEF_CFG, c));
  const getState = () => GM_getValue(K_STATE, { online:false, ts:0, running:false, captcha:false, tokenOk:false, channelId:"", user:"", sent:0, hunt:0, battle:0, cfWins:0, cfLosses:0, cfNet:0, cfBet:100, last:"—", method:"" });
  const setState = (s) => GM_setValue(K_STATE, Object.assign({}, getState(), s, { ts:Date.now() }));
  const pushLog = (tag, msg) => {
    const logs = GM_getValue(K_LOGS, []);
    logs.push({ t:new Date().toTimeString().slice(0,8), tag:String(tag||"INFO"), m:String(msg||"").slice(0,220) });
    if (logs.length > 150) logs.splice(0, logs.length - 150);
    GM_setValue(K_LOGS, logs);
  };
  if (IS_PANEL) {
    const emit = () => window.postMessage({ from:"ridowo-bridge", type:"snapshot", version:"3.0.0", cfg:getCfg(), state:getState(), logs:GM_getValue(K_LOGS, []) }, "*");
    window.addEventListener("message", (ev) => {
      if (ev.source !== window || !ev.data || ev.data.from !== "ridowo-panel") return;
      const d = ev.data;
      if (d.type === "setCfg") setCfg(d.cfg);
      else if (d.type === "cmd") GM_setValue(K_CMD, { id:Date.now()+"-"+Math.random(), action:d.action, payload:d.payload||{} });
      else if (d.type === "clearLogs") GM_setValue(K_LOGS, []);
      else if (d.type === "sync") emit();
    });
    try { GM_addValueChangeListener(K_STATE, emit); GM_addValueChangeListener(K_LOGS, emit); GM_addValueChangeListener(K_CFG, emit); } catch (e) {}
    const boot = () => { window.postMessage({ from:"ridowo-bridge", type:"ready", version:"3.0.0" }, "*"); emit(); };
    document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", boot) : boot();
    setInterval(emit, 2000);
    return;
  }
  if (!IS_DISCORD) return;
  const pageWin = typeof unsafeWindow !== "undefined" ? unsafeWindow : window;
  let capturedToken = "";
  const saveToken = (t) => { if (typeof t !== "string") return; const c = t.replace(/^["']|["']$/g, "").trim(); if (c.length >= 20 && !c.startsWith("Bot ") && !c.startsWith("Bearer ")) capturedToken = c; };
  try {
    const o = pageWin.XMLHttpRequest && pageWin.XMLHttpRequest.prototype.setRequestHeader;
    if (o && !pageWin.__ridowoXhr3) { pageWin.__ridowoXhr3 = true; pageWin.XMLHttpRequest.prototype.setRequestHeader = function (k, v) { try { if (String(k).toLowerCase() === "authorization") saveToken(String(v)); } catch (e) {} return o.apply(this, arguments); }; }
  } catch (e) {}
  try {
    const f = pageWin.fetch;
    if (f && !pageWin.__ridowoFetch3) {
      pageWin.__ridowoFetch3 = true;
      pageWin.fetch = function (i, init) {
        try { const h = init && init.headers; if (h) { if (typeof h.get === "function") saveToken(h.get("Authorization")||h.get("authorization")||""); else if (Array.isArray(h)) h.forEach(([k,v])=>String(k).toLowerCase()==="authorization"&&saveToken(String(v))); else if (typeof h==="object") Object.keys(h).forEach((k)=>k.toLowerCase()==="authorization"&&saveToken(String(h[k]))); } } catch (e) {}
        return f.apply(this, arguments);
      };
    }
  } catch (e) {}
  function getToken() {
    if (capturedToken) return capturedToken;
    try { const ifr = document.createElement("iframe"); ifr.style.display="none"; document.documentElement.appendChild(ifr); saveToken(ifr.contentWindow && ifr.contentWindow.localStorage && ifr.contentWindow.localStorage.getItem("token")); ifr.remove(); } catch (e) {}
    try { if (!capturedToken) saveToken(window.localStorage && window.localStorage.getItem("token")); } catch (e) {}
    return capturedToken;
  }
  let running=false, captchaHit=false, sent=0, huntCnt=0, battleCnt=0, cfWins=0, cfLosses=0, cfNet=0;
  let cfBet=Math.max(1,Number(getCfg().cfBase)||100), lastSeenMsgId="", lastMsg="—", lastMethod="", currentUser="", queue=[];
  let loopTimer=null, cfTimer=null, pollTimer=null, audioCtx=null;
  const lastRunAt = { daily:0, sell:0, lottery:0, cookie:0, hb:0, quest:0, custom:0 };
  const getUrlCh = () => (location.pathname.match(/\/channels\/(?:@me|\d+)\/(\d+)/) || [])[1] || "";
  const activeCh = () => { const c = getCfg(); return (c.channelId && c.channelId.trim()) || getUrlCh(); };
  function syncState(ex) { setState(Object.assign({ online:true, running, captcha:captchaHit, tokenOk:!!getToken(), channelId:activeCh(), user:currentUser, sent, hunt:huntCnt, battle:battleCnt, cfWins, cfLosses, cfNet, cfBet, last:lastMsg, method:lastMethod }, ex||{})); }
  async function fetchMe() { const tok=getToken(); if (!tok||currentUser) return; try { const r=await fetch("https://discord.com/api/v9/users/@me",{headers:{Authorization:tok}}); if(r.ok){const u=await r.json(); currentUser=u.global_name||u.username||""; pushLog("SYSTEM","Oturum algilandi: "+currentUser); syncState();} } catch(e){} }
  function applyWakeLock(on) { try { if(on){ const AC=window.AudioContext||window.webkitAudioContext; if(!audioCtx&&AC){audioCtx=new AC();const o=audioCtx.createOscillator(),g=audioCtx.createGain();g.gain.value=0.0001;o.frequency.value=20;o.connect(g);g.connect(audioCtx.destination);o.start();} if(audioCtx&&audioCtx.state==="suspended")audioCtx.resume(); if(navigator.wakeLock&&navigator.wakeLock.request)navigator.wakeLock.request("screen").catch(()=>{}); } else if(audioCtx&&audioCtx.state==="running")audioCtx.suspend(); } catch(e){} }
  function beep() { try { const AC=window.AudioContext||window.webkitAudioContext; if(!AC)return; const c=new AC(),o=c.createOscillator(),g=c.createGain(); g.gain.value=0.2;o.frequency.value=880;o.connect(g);g.connect(c.destination);o.start();setTimeout(()=>{o.stop();c.close();},450); } catch(e){} }
  const nonce = () => String(BigInt(Date.now() - 1420070400000) << 22n);
  async function sendAPI(ch, content) { const tok=getToken(); if(!tok) return {ok:false,reason:"no_token"}; try { const r=await fetch(`https://discord.com/api/v9/channels/${ch}/messages`,{method:"POST",headers:{Authorization:tok,"Content-Type":"application/json"},body:JSON.stringify({content,nonce:nonce(),tts:false})}); return r.ok?{ok:true}:{ok:false,reason:"HTTP "+r.status}; } catch(e){ return {ok:false,reason:String(e.message||e)}; } }
  function findBox() { for(const s of ['div[role="textbox"][data-slate-editor="true"]','div[role="textbox"][contenteditable="true"]','[class*="slateTextArea"] div[contenteditable="true"]','[class*="channelTextArea"] textarea','textarea[placeholder*="Message"]','textarea[placeholder*="Mesaj"]','main div[contenteditable="true"]']){ for(const el of document.querySelectorAll(s)){ const r=el.getBoundingClientRect(); if(r.width>40&&r.height>12)return el; } } return null; }
  function sendDOM(content) { const b=findBox(); if(!b)return false; try{ b.focus(); if(b.tagName==="TEXTAREA"||b.tagName==="INPUT"){const set=Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype,"value")?.set;set?set.call(b,content):b.value=content;b.dispatchEvent(new Event("input",{bubbles:true}));}else{const dt=new DataTransfer();dt.setData("text/plain",content);if(b.dispatchEvent(new ClipboardEvent("paste",{clipboardData:dt,bubbles:true,cancelable:true}))){document.execCommand("selectAll",false,null);document.execCommand("insertText",false,content);}} setTimeout(()=>["keydown","keypress","keyup"].forEach((ty)=>b.dispatchEvent(new KeyboardEvent(ty,{key:"Enter",code:"Enter",keyCode:13,which:13,bubbles:true,cancelable:true}))),140); return true; }catch(e){return false;} }
  async function sendCmd(content) {
    const cfg=getCfg(), ch=activeCh(); if(!ch){lastMsg="Kanal yok (Discord'da kanal ac veya Ayar'a Kanal ID yaz)";pushLog("WARN",lastMsg);syncState();return false;}
    if(cfg.sendMode!=="dom"){ const a=await sendAPI(ch,content); if(a.ok){sent++;if(/\bh\b/i.test(content))huntCnt++;if(/\bb\b/i.test(content))battleCnt++;lastMethod="API";lastMsg=content;pushLog("CMD","[API] "+content);syncState();return true;} if(cfg.sendMode==="api"){lastMethod="API!";lastMsg=a.reason;pushLog("ERROR","API hatasi: "+a.reason);syncState();return false;} }
    if(sendDOM(content)){sent++;if(/\bh\b/i.test(content))huntCnt++;if(/\bb\b/i.test(content))battleCnt++;lastMethod="DOM";lastMsg=content;pushLog("CMD","[DOM] "+content);syncState();return true;}
    lastMethod="ERR";lastMsg="Mesaj kutusu/Token bulunamadi";pushLog("ERROR",lastMsg);syncState();return false;
  }
  const isCap=(s)=>{s=(s||"").toLowerCase();return s.includes("please complete your captcha")||s.includes("are you a real human")||s.includes("verify that you are human")||s.includes("please dm me with only the following");};
  function hitCap(d){if(captchaHit)return;running=false;captchaHit=true;clearTimers();lastMsg="CAPTCHA algilandi! Durduruldu.";pushLog("CAPTCHA",d||lastMsg);beep();syncState();}
  function onOwoMsg(m){const cfg=getCfg(),txt=(m.content||"")+" "+(m.embeds||[]).map((e)=>`${e.title||""} ${e.description||""}`).join(" ");if(isCap(txt))return hitCap((m.content||"").slice(0,140));const low=txt.toLowerCase();if(low.includes("you won")&&(low.includes("flipped")||low.includes("spent"))){const w=txt.replace(/,/g,"").match(/won\s+(\d+)/i);const g=Math.max(0,(w?Number(w[1]):cfBet)-cfBet);cfWins++;cfNet+=g;pushLog("CF","Kazandin! +"+g+" (Net: "+cfNet+")");cfBet=Math.max(1,Number(cfg.cfBase)||100);syncState();}else if(low.includes("you lost")&&(low.includes("flipped")||low.includes("spent"))){cfLosses++;cfNet-=cfBet;pushLog("CF","Kaybettin! -"+cfBet+" (Net: "+cfNet+")");const nx=Math.floor(cfBet*Math.max(1,Number(cfg.cfMult)||2));cfBet=nx>Math.max(1,Number(cfg.cfMax)||50000)?Math.max(1,Number(cfg.cfBase)||100):nx;syncState();}}
  async function pollMsgs(){if(!running)return;if(isCap(document.body&&document.body.innerText))return hitCap("Sayfada CAPTCHA");const ch=activeCh(),tok=getToken();if(!ch||!tok)return;try{const r=await fetch(`https://discord.com/api/v9/channels/${ch}/messages?limit=8`,{headers:{Authorization:tok}});if(!r.ok)return;for(const m of (await r.json()).slice().reverse()){if(!m||!m.id||(lastSeenMsgId&&BigInt(m.id)<=BigInt(lastSeenMsgId)))continue;lastSeenMsgId=m.id;if(m.author&&m.author.id===OWO_BOT_ID)onOwoMsg(m);}}catch(e){}}
  function buildQ(){const c=getCfg(),p=(c.prefix||"owo").trim(),tg=(c.target||"").trim(),n=Date.now(),q=[];if(c.hunt)q.push(`${p} h`);if(c.battle)q.push(`${p} b`);if(c.owo)q.push(p);if(c.pray)q.push(tg?`${p} pray ${tg}`:`${p} pray`);if(c.curse)q.push(tg?`${p} curse ${tg}`:`${p} curse`);if(c.daily&&n-lastRunAt.daily>86400e3){q.push(`${p} daily`);lastRunAt.daily=n;}if(c.cookie&&n-lastRunAt.cookie>86400e3){q.push(tg?`${p} cookie ${tg}`:`${p} cookie`);lastRunAt.cookie=n;}if(c.lottery&&n-lastRunAt.lottery>86400e3){q.push(`${p} lottery ${Math.max(1,Number(c.lotteryAmt)||250)}`);lastRunAt.lottery=n;}if(c.sell&&n-lastRunAt.sell>Math.max(2,Number(c.sellMin)||15)*6e4){q.push(`${p} sell all`);lastRunAt.sell=n;}if(c.hb&&n-lastRunAt.hb>30*6e4){q.push(`${p} hb`);lastRunAt.hb=n;}if(c.quest&&n-lastRunAt.quest>60*6e4){q.push(`${p} q`);lastRunAt.quest=n;}if(c.customCmd&&c.customCmd.trim()&&n-lastRunAt.custom>Math.max(1,Number(c.customMin)||10)*6e4){q.push(c.customCmd.trim());lastRunAt.custom=n;}if(c.slotsOn)q.push(`${p} slots ${Math.max(1,Number(c.slotsBet)||100)}`);return q;}
  const dly=(a,b)=>{a=Math.max(5,Number(a)||16);b=Math.max(a,Number(b)||23);return(a+Math.random()*(b-a))*1000;};
  function clearTimers(){if(loopTimer)clearTimeout(loopTimer);if(cfTimer)clearTimeout(cfTimer);if(pollTimer)clearInterval(pollTimer);loopTimer=cfTimer=pollTimer=null;}
  async function mainTick(){if(!running)return;const c=getCfg();if(!queue.length)queue=buildQ();if(queue.length)await sendCmd(queue.shift());loopTimer=setTimeout(mainTick,dly(c.minSec,c.maxSec));}
  async function cfTick(){const c=getCfg();if(!running||!c.cfOn)return;const s=c.cfSide==="h"?"h":c.cfSide==="t"?"t":(Math.random()<0.5?"h":"t");await sendCmd(`${(c.prefix||"owo").trim()} cf ${cfBet} ${s}`);cfTimer=setTimeout(cfTick,dly(Math.max(15,Number(c.cfSec)||18),Math.max(18,(Number(c.cfSec)||18)+6)));}
  function startBot(){if(running)return;const c=getCfg();captchaHit=false;running=true;queue=buildQ();cfBet=Math.max(1,Number(c.cfBase)||100);if(c.wakelock)applyWakeLock(true);pushLog("SYSTEM","Web Engine baslatildi.");syncState();mainTick();if(c.cfOn)cfTimer=setTimeout(cfTick,4000);pollTimer=setInterval(pollMsgs,4500);}
  function stopBot(){if(!running&&!captchaHit)return;running=false;captchaHit=false;clearTimers();pushLog("SYSTEM","Web Engine durduruldu.");syncState();}
  try{GM_addValueChangeListener(K_CMD,(_n,_o,v)=>{if(!v||!v.action)return;if(v.action==="start")startBot();else if(v.action==="stop")stopBot();else if(v.action==="send"&&v.payload&&v.payload.text)sendCmd(String(v.payload.text));else if(v.action==="wake")applyWakeLock(!!(v.payload&&v.payload.on));else if(v.action==="reset"){sent=huntCnt=battleCnt=cfWins=cfLosses=cfNet=0;cfBet=Math.max(1,Number(getCfg().cfBase)||100);pushLog("SYSTEM","Istatistikler sifirlandi.");syncState();}else if(v.action==="grabChannel"){const ch=getUrlCh();if(ch){const c=getCfg();c.channelId=ch;setCfg(c);pushLog("SYSTEM","Kanal ID alindi: "+ch);syncState();}}});}catch(e){}
  function renderPill(){if(!document.body||document.getElementById("ridowo-v3-pill"))return;const d=document.createElement("div");d.id="ridowo-v3-pill";d.innerHTML=`<a href="https://ridowo-relay.yilmazridvan010.workers.dev/_web" target="_blank" rel="noopener" style="position:fixed;right:12px;bottom:76px;z-index:2147483647;display:flex;align-items:center;gap:6px;background:#14090c;border:1px solid #5b2131;border-radius:999px;padding:6px 11px;color:#fbbf24;text-decoration:none;font:700 11px system-ui;box-shadow:0 6px 18px rgba(0,0,0,.5)"><span id="ro3-dot" style="width:8px;height:8px;border-radius:50%;background:#9ca3af;display:inline-block"></span>ridOWO Panel ↗</a>`;document.body.appendChild(d);setInterval(()=>{const dot=document.getElementById("ro3-dot");if(dot)dot.style.background=captchaHit?"#ef4444":(running?"#22c55e":(getToken()?"#fbbf24":"#9ca3af"));},1500);}
  try{GM_registerMenuCommand("Web Paneli Ac",()=>window.open("https://ridowo-relay.yilmazridvan010.workers.dev/_web","_blank"));GM_registerMenuCommand("Baslat / Durdur",()=>running?stopBot():startBot());}catch(e){}
  function init(){if(!document.body)return setTimeout(init,500);getToken();fetchMe();syncState();renderPill();setInterval(()=>{getToken();fetchMe();syncState();},4000);}
  document.readyState==="loading"?document.addEventListener("DOMContentLoaded",init):init();
})();
