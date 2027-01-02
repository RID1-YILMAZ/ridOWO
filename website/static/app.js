function showToast(msg) {
  const el = document.getElementById("toast");
  if (!el) return;
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
}

function getCsrfToken() {
  const m = document.querySelector('meta[name="csrf-token"]');
  return m ? m.getAttribute("content") : "";
}

async function api(url, opts = {}) {
  const headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
  const method = (opts.method || "GET").toUpperCase();
  if (method !== "GET" && method !== "HEAD") {
    const tok = getCsrfToken();
    if (tok) headers["X-CSRF-Token"] = tok;
  }
  const res = await fetch(url, { ...opts, headers });
  if (res.status === 401) {
    window.location.href = "/login";
    throw new Error("Oturum gerekli");
  }
  const data = await res.json();
  if (!res.ok || data.ok === false) {
    showToast(data.error || "İşlem başarısız");
    throw new Error(data.error || "Hata");
  }
  return data;
}

async function copyId(val) {
  if (!val) return;
  try {
    await navigator.clipboard.writeText(String(val));
  } catch (e) {
    const t = document.createElement("textarea");
    t.value = String(val);
    document.body.appendChild(t);
    t.select();
    document.execCommand("copy");
    document.body.removeChild(t);
  }
  if (typeof showToast === "function") showToast("ID kopyalandı: " + val);
}

/* Unified Theme Engine */
const RID_THEMES = ["crimson", "purple", "midnight", "emerald", "amber", "carbon", "discord", "amoled", "sakura", "custom"];
function _clearCT() {
  ["--bg","--surface","--text","--accent","--accent-soft","--border","--accent2","--muted"].forEach(k => document.documentElement.style.removeProperty(k));
}
function _applyCT(o) {
  if (!o) return;
  const r = document.documentElement.style;
  if (o.bg) r.setProperty("--bg", o.bg);
  if (o.surface) r.setProperty("--surface", o.surface);
  if (o.text) r.setProperty("--text", o.text);
  if (o.accent) {
    r.setProperty("--accent", o.accent);
    r.setProperty("--accent-soft", o.accent + "2b");
    r.setProperty("--border", o.accent + "55");
  }
  if (o.accent2) {
    r.setProperty("--accent2", o.accent2);
    r.setProperty("--muted", o.accent2);
  }
}
function setThemeV2(name) {
  const th = RID_THEMES.includes(name) ? name : "crimson";
  document.documentElement.setAttribute("data-theme", th);
  try { localStorage.setItem("ridowo_theme", th); } catch (e) {}
  if (th === "custom") {
    try { _applyCT(JSON.parse(localStorage.getItem("ridowo_custom_theme") || "null")); } catch (e) {}
  } else {
    _clearCT();
  }
  const sel = document.getElementById("theme-switcher");
  if (sel && sel.value !== th) sel.value = th;
}
function applyTheme(name) { setThemeV2(name); }
function saveCustomTheme(obj) {
  try { localStorage.setItem("ridowo_custom_theme", JSON.stringify(obj)); } catch (e) {}
  setThemeV2("custom");
}
function resetCustomTheme() {
  _clearCT();
  try { localStorage.removeItem("ridowo_custom_theme"); } catch (e) {}
  setThemeV2("crimson");
}
function setModeV2(mode) {
  const m = mode === "light" ? "light" : "dark";
  document.documentElement.setAttribute("data-mode", m);
  try { localStorage.setItem("ridowo_mode", m); } catch (e) {}
}

/* Saved Accounts */
function getSavedAccounts() {
  try {
    const arr = JSON.parse(localStorage.getItem("ridowo_saved_accounts") || "[]");
    return Array.isArray(arr) ? arr : [];
  } catch (e) { return []; }
}
function rememberAccount(username) {
  username = String(username || "").trim();
  if (!username) return;
  const list = getSavedAccounts().filter(a => a && a.username !== username);
  list.unshift({ username, lastUsed: new Date().toISOString() });
  try { localStorage.setItem("ridowo_saved_accounts", JSON.stringify(list.slice(0, 10))); } catch (e) {}
}
function forgetAccount(username) {
  const list = getSavedAccounts().filter(a => a && a.username !== username);
  try { localStorage.setItem("ridowo_saved_accounts", JSON.stringify(list)); } catch (e) {}
}
(function () {
  const chip = document.querySelector(".user-chip");
  if (chip) {
    const name = chip.textContent.replace(/^@/, "").trim();
    if (name && !name.includes("{")) rememberAccount(name);
  }
  if (getSavedAccounts().length > 1) document.body.classList.add("multi-account");
})();

/* Side Feed (Webhooks + Logs) */
function toggleSideLogs() {
  const collapsed = document.body.classList.toggle("logs-collapsed");
  try { localStorage.setItem("ridowo_logs_collapsed", collapsed ? "1" : "0"); } catch (e) {}
  const btn = document.getElementById("side-log-toggle");
  if (btn) btn.textContent = collapsed ? "📜 Logs ◂" : "📜 Logs ▸";
}
function _cleanLogTxt(raw) {
  try {
    const doc = new DOMParser().parseFromString(String(raw || ""), "text/html");
    return (doc.body.textContent || "").replace(/\s+/g, " ").trim();
  } catch (e) {
    return String(raw || "").replace(/<[^>]*>/g, "").replace(/\s+/g, " ").trim();
  }
}
function _escHtml(s) {
  return String(s || "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}

let __sideTab = "wh";
try { __sideTab = localStorage.getItem("ridowo_side_tab") || "wh"; } catch (e) {}
function setSideTab(tab) {
  __sideTab = tab === "lg" ? "lg" : "wh";
  try { localStorage.setItem("ridowo_side_tab", __sideTab); } catch (e) {}
  const whB = document.getElementById("side-webhooks-body");
  const lgB = document.getElementById("side-logs-body");
  const tWh = document.getElementById("st-wh");
  const tLg = document.getElementById("st-lg");
  if (whB) whB.style.display = __sideTab === "wh" ? "flex" : "none";
  if (lgB) lgB.style.display = __sideTab === "lg" ? "flex" : "none";
  if (tWh) tWh.classList.toggle("secondary", __sideTab !== "wh");
  if (tLg) tLg.classList.toggle("secondary", __sideTab !== "lg");
  _pollSideFeed();
}
async function _pollSideLogs() {
  const box = document.getElementById("side-logs-body");
  if (!box || window.innerWidth < 900 || document.body.classList.contains("logs-collapsed")) return;
  try {
    const r = await fetch("/api/logs");
    if (!r.ok) return;
    const data = await r.json();
    const list = (data.logs || []).slice(-30);
    box.innerHTML = list.map(e => {
      const t = _cleanLogTxt(typeof e === "object" && e ? (e.message || e.content || JSON.stringify(e)) : e);
      return t ? `<div class="side-log-row">${_escHtml(t)}</div>` : "";
    }).join("") || "—";
    box.scrollTop = box.scrollHeight;
  } catch (e) {}
}
async function _pollSideFeed() {
  if (window.innerWidth < 900 || document.body.classList.contains("logs-collapsed")) return;
  if (__sideTab === "wh") {
    const box = document.getElementById("side-webhooks-body");
    if (!box) return;
    try {
      const r = await fetch("/api/webhooks");
      if (!r.ok) return;
      const d = await r.json();
      const items = d.items || [];
      box.innerHTML = items.length ? items.map(it => {
        const col = it.color || "var(--accent)";
        return `<div class="side-log-row side-wh-row" style="border-left-color:${_escHtml(col)};">
          <div class="side-wh-head"><b>${_escHtml(it.title || "Webhook")}</b><span>${_escHtml(it.ts || "")}</span></div>
          ${it.body ? `<div class="side-wh-body">${_escHtml(it.body)}</div>` : ""}
        </div>`;
      }).join("") : `<div class="stat-label" style="padding:8px 0;">—</div>`;
    } catch (e) {}
  } else {
    _pollSideLogs();
  }
}
async function clearSideFeed() {
  const url = __sideTab === "wh" ? "/api/webhooks/clear" : "/api/logs/clear";
  try { await api(url, { method: "POST" }); } catch (e) {}
  _pollSideFeed();
}

(function () {
  let th = "crimson", md = "dark", col = "0";
  try {
    th = localStorage.getItem("ridowo_theme") || "crimson";
    md = localStorage.getItem("ridowo_mode") || "dark";
    col = localStorage.getItem("ridowo_logs_collapsed") || "0";
  } catch (e) {}
  setThemeV2(th);
  setModeV2(md);
  if (col === "1") document.body.classList.add("logs-collapsed");
  document.addEventListener("DOMContentLoaded", () => {
    const btn = document.getElementById("side-log-toggle");
    if (btn) btn.textContent = document.body.classList.contains("logs-collapsed") ? "📜 Logs ◂" : "📜 Logs ▸";
    setSideTab(__sideTab);
    setInterval(_pollSideFeed, 4000);
  });
})();

/* Captcha Banner & Language/Bot Switcher */
(function(){
  if (location.pathname.startsWith("/login")) return;
  const el = document.createElement("div");
  el.id = "ridowo-captcha-banner";
  el.style.cssText = "display:none;position:fixed;inset:0;z-index:9999;background:rgba(15,0,0,.92);backdrop-filter:blur(6px);color:#fff;align-items:center;justify-content:center;padding:24px;text-align:center;";
  el.innerHTML = `<div style="max-width:520px;width:100%;background:#1e0a0a;border:2px solid #ef4444;border-radius:16px;padding:28px 22px;box-shadow:0 20px 60px rgba(239,68,68,.35);">
    <div style="font-size:46px;margin-bottom:10px;">⚠️</div>
    <h2 style="margin:0 0 8px;font-size:24px;color:#fecaca;">CAPTCHA ALGILANDI!</h2>
    <p style="margin:0 0 18px;font-size:14px;color:#fca5a5;">Doğrulamayı tamamladıktan sonra OwO DM mesajıyla bot otomatik devam eder.</p>
    <a id="ridowo-cap-btn" href="https://owobot.com/captcha" target="_blank" rel="noopener" style="display:inline-block;background:#ef4444;color:#fff;font-weight:700;padding:12px 24px;border-radius:10px;text-decoration:none;font-size:15px;">Captcha Sitesini Aç</a>
    <div style="margin-top:14px;font-size:12px;color:#fca5a5;word-break:break-all;">Link: <code id="ridowo-cap-link" style="color:#fff;">https://owobot.com/captcha</code></div>
  </div>`;
  document.addEventListener("DOMContentLoaded", () => {
    document.body.appendChild(el);
    const pollCap = async () => {
      try {
        const r = await fetch("/api/status");
        if (!r.ok) return;
        const s = await r.json();
        const url = s.captcha_url || "https://owobot.com/captcha";
        const b = document.getElementById("ridowo-cap-btn");
        const l = document.getElementById("ridowo-cap-link");
        if (b) b.href = url;
        if (l) l.textContent = url;
        el.style.display = s.captcha ? "flex" : "none";
        if (s.language && document.documentElement.lang && s.language.toLowerCase() !== document.documentElement.lang.toLowerCase()) {
          location.reload();
          return;
        }
        const bs = document.getElementById("bot-switcher");
        if (bs && Array.isArray(s.bots) && s.bots.length > 1) {
          bs.style.display = "";
          if (bs.options.length !== s.bots.length) {
            bs.innerHTML = s.bots.map(x => `<option value="${x.idx}">${_escHtml(x.name||"")}</option>`).join("");
          }
          if (typeof s.active_bot_idx === "number") bs.value = String(s.active_bot_idx);
        }
      } catch(e){}
    };
    pollCap();
    setInterval(pollCap, 4000);
  });
})();

async function switchLanguage(code) {
  try {
    const r = await api("/api/language", { method: "POST", body: JSON.stringify({ language: code }) });
    if (r && r.ok) location.reload();
  } catch (e) {}
}

async function switchBotAccount(idx) {
  try {
    const r = await api("/api/bots/select", { method: "POST", body: JSON.stringify({ idx: Number(idx) }) });
    if (r && r.ok) location.reload();
  } catch (e) {}
}
