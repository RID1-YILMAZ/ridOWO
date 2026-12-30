/*
This file is part of owo-dusk.

Copyright (c) 2024-present EchoQuill

Portions of this file are based on code by EchoQuill, licensed under the
GNU General Public License v3.0 (GPL-3.0).

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.
*/

var password = localStorage.getItem("password") || prompt("Enter Password");

if (password) {
    localStorage.setItem("password", password);
} else {
    alert("Password is required.");
    location.reload();
}
var chartInstances = {};

document.addEventListener("DOMContentLoaded", async () => {
    await handle_charts();
    setInterval(async () => {
        const data = await fetch_data("/api/console", false);
        console.log(data);
        logMessage(data);
    }, 3000);
});

function logMessage(data) {
    const consoleElement = document.getElementById("messages");

    consoleElement.innerHTML = data;
    consoleElement.scrollTop = consoleElement.scrollHeight;
}

async function handle_gamble_earnings_chart() {
    const data = await fetch_data("/api/fetch_gamble_data");
    console.log(data);

    var ctx = document.getElementById("gamble_earnings").getContext("2d");
    chartInstances["gamble_earnings"] = new Chart(ctx, {
        type: "line",
        data: {
            labels: [
                "12 AM",
                "1 AM",
                "2 AM",
                "3 AM",
                "4 AM",
                "5 AM",
                "6 AM",
                "7 AM",
                "8 AM",
                "9 AM",
                "10 AM",
                "11 AM",
                "12 PM",
                "1 PM",
                "2 PM",
                "3 PM",
                "4 PM",
                "5 PM",
                "6 PM",
                "7 PM",
                "8 PM",
                "9 PM",
                "10 PM",
                "11 PM",
            ],
            datasets: [
                {
                    label: "Kazanç",
                    data: data.win_data,
                    fill: false,
                    borderColor: "rgb(0, 200, 0)",
                    backgroundColor: "rgb(0, 200, 0)",
                    tension: 0.2,
                },
                {
                    label: "Kayıp",
                    data: data.lose_data,
                    borderColor: "rgb(220, 53, 69)",
                    backgroundColor: "rgb(220, 53, 69)",
                    tension: 0.2,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: {
                mode: "index",
                intersect: false,
            },
            plugins: {
                legend: {
                    position: "top",
                    labels: {
                        boxWidth: 10,
                        font: { size: 11 }
                    }
                },
                zoom: {
                    pan: {
                        enabled: true,
                        mode: 'xy'
                    },
                    zoom: {
                        wheel: { enabled: true },
                        pinch: { enabled: true },
                        drag: { enabled: true },
                        mode: 'xy'
                    }
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: "Kazanç/Kayıp sayısı",
                    },
                    grid: {
                        display: true,
                        color: "rgba(102, 64, 199, 0.3)",
                    },
                },
                x: {
                    title: {
                        display: true,
                        text: "Günün Saati",
                    },
                    grid: {
                        display: true,
                        color: "rgba(102, 64, 199, 0.3)",
                    },
                },
            },
        },
    });
}

async function handle_weekly_runtimes_chart() {
    const data = await fetch_data("/api/fetch_weekly_runtime");
    console.log(data);

    var ctx = document.getElementById("weekly_runtimes");
    chartInstances["weekly_runtimes"] = new Chart(ctx, {
        type: "bar",
        data: {
            labels: [
                "Monday",
                "Tuesday",
                "Wednesday",
                "Thursday",
                "Friday",
                "Saturday",
                "Sunday",
            ],
            datasets: [
                {
                    label: "Çalışma Dakikası",
                    data: data.runtime_data,
                    backgroundColor: [
                        "rgb(190, 128, 248)",
                        "rgb(170, 88, 247)",
                        "rgb(130, 45, 209)",
                        "rgb(121, 28, 209)",
                        "rgb(102, 10, 189)",
                        "rgb(78, 4, 146)",
                        "rgb(53, 3, 100)",
                    ],
                    hoverOffset: 4,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: {
                mode: "index",
                intersect: false,
            },
            plugins: {
                legend: {
                    position: "top",
                    labels: {
                        boxWidth: 10,
                        font: { size: 11 }
                    }
                },
                zoom: {
                    pan: {
                        enabled: true,
                        mode: 'xy'
                    },
                    zoom: {
                        wheel: { enabled: true },
                        pinch: { enabled: true },
                        drag: { enabled: true },
                        mode: 'xy'
                    }
                }
            },
            scales: {
                x: {
                    grid: {
                        display: true,
                        color: "rgba(102, 64, 199, 0.3)",
                    },
                },
                y: {
                    beginAtZero: true,
                    grid: {
                        display: true,
                        color: "rgba(102, 64, 199, 0.3)",
                    },
                },
            },
        },
    });

    var ctx = document.getElementById("total_uptime_card");
    ctx.innerText = uptime_calc(data.current_uptime);
}

async function handle_cowoncy_earnings_chart() {
    const data = await fetch_data("/api/fetch_cowoncy_data");
    console.log(data);

    var ctx = document.getElementById("cowoncy_earnings");
    chartInstances["cowoncy_earnings"] = new Chart(ctx, {
        type: "line",
        data: data.data,
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: {
                mode: "index",
                intersect: false,
            },
            plugins: {
                legend: {
                    position: "top",
                    labels: {
                        boxWidth: 10,
                        font: { size: 11 }
                    }
                },
                zoom: {
                    limits: {
                        y: { min: 0, max: 'original' },
                    },
                    pan: {
                        enabled: true,
                        mode: 'xy',
                    },
                    zoom: {
                        wheel: { enabled: true },
                        pinch: { enabled: true },
                        mode: 'xy',
                    }
                }
            },
            scales: {
                x: {
                    type: "category",
                    ticks: {
                        maxRotation: 45,
                        minRotation: 30,
                    },
                    grid: {
                        display: true,
                        color: "rgba(102, 64, 199, 0.3)",
                    },
                },
                y: {
                    beginAtZero: true,
                    stacked: true,
                    ticks: {
                        stepSize: 200,
                    },
                    grid: {
                        display: true,
                        color: "rgba(102, 64, 199, 0.3)",
                    },
                },
            },
        },
    });

    var ctx = document.getElementById("total_cash_card");
    ctx.innerText = data.total_cash;
    var ctx = document.getElementById("total_captchas_card");
    ctx.innerText = data.total_captchas;
}

async function handle_total_commands_chart() {
    var ctx = document.getElementById("total_commands");
    const data = await fetch_data("/api/fetch_cmd_data");
    console.log(data);

    chartInstances["total_commands"] = new Chart(ctx, {
        type: "doughnut",
        data: {
            labels: data.command_names,
            datasets: [
                {
                    label: "Gönderim Sayısı",
                    data: data.count,
                    backgroundColor: generateRandomRGB(data.count),
                    hoverOffset: 4,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: {
                mode: "index",
                intersect: false,
            },
            plugins: {
                legend: {
                    position: "left",
                    labels: {
                        boxWidth: 10,
                        font: { size: 11 }
                    }
                },
            },
        },
    });

    let temp = 0;
    for (let i = 0; i < data.count.length; i++) {
        temp += data.count[i];
    }
    var ctx = document.getElementById("total_commands_card");
    ctx.innerText = temp;
}

async function fetch_data(api_addr, is_json = true) {
    try {
        const response = await fetch(api_addr, {
            method: "GET",
            headers: {
                password: password,
            },
        });

        if (!response.ok) {
            throw new Error("Failed to fetch command data");
        }

        let data;
        if (is_json) {
            data = await response.json();
        } else {
            data = await response.text();
            console.log("success in fetching data!");
            return data;
        }

        if (data.status !== "success") {
            throw new Error("API returned an error");
        } else {
            console.log("success in fetching data!");
            return data;
        }
    } catch (error) {
        console.error("Error when fetching data:", error);
    }
}

function generateRandomRGB(arr) {
    return arr.map(() => {
        const r = Math.floor(Math.random() * 156);
        const g = Math.floor(Math.random() * 256);
        const b = Math.floor(Math.random() * 256);
        return `rgb(${r}, ${g}, ${b})`;
    });
}
async function handle_charts() {
    for (const item of ["total_commands", "cowoncy_earnings", "gamble_earnings", "weekly_runtimes"]) {
        if (chartInstances[item]) {
            // this returns `undefined` if none, safe!
            chartInstances[item].destroy()
        }
    }

    await handle_total_commands_chart();
    await handle_cowoncy_earnings_chart();
    await handle_weekly_runtimes_chart();
    await handle_gamble_earnings_chart();
}

function uptime_calc(arr) {
    let sec = arr[1] - arr[0];

    const hours = Math.floor(sec / 3600);
    const minutes = Math.floor((sec % 3600) / 60);
    let seconds = Math.round(sec % 60);

    if (seconds === 60) {
        seconds = 0;
        if (minutes === 59) {
            minutes = 0;
            hours += 1;
        } else {
            minutes += 1;
        }
    }

    const h = String(hours).padStart(2, "0");
    const m = String(minutes).padStart(2, "0");
    const s = String(seconds).padStart(2, "0");

    return `${h}:${m}:${s}`;
}

async function resetChart(chartId) {
    /*const chart = chartInstances[chartId];
    if (chart) {
        chart.resetZoom();
    }*/
    await handle_charts()
}


async function refreshDashStatus() {
    try {
        const res = await fetch("/api/status", { headers: { password: password } });
        if (!res.ok) return;
        const json = await res.json();
        const bar = document.getElementById("bot-status-bar");
        if (!bar || !json.accounts || !json.accounts.length) {
            if (bar) bar.textContent = "Henüz bağlı bot hesabı yok.";
            return;
        }
        const a = json.accounts[0];
        const state = a.captcha ? "CAPTCHA!" : (a.sleep ? "Uyku/Duraklatıldı" : "Aktif");
        const rs = a.rsearch_terms.length ? a.rsearch_terms.join(", ") : "Kapalı";
        const must = a.rsearch_must.length ? ` (zorunlu: ${a.rsearch_must.join(", ")})` : "";
        const lp = a.loop_active ? `Aktif (${a.loop_channels.length} kanal / ${a.loop_interval || "?"}s)` : "Kapalı";
        bar.textContent = `Hesap: ${a.username} | Durum: ${state} | Kanal: ${a.channel_id} | Wah: ${a.wah_cash} | rsearch: ${rs}${must} | Döngü: ${lp}`;
    } catch (e) {}
}

async function sendDashCmd(cmd) {
    const out = document.getElementById("dash-cmd-result");
    if (!cmd || !cmd.trim()) return;
    try {
        const res = await fetch("/api/command", {
            method: "POST",
            headers: { "Content-Type": "application/json", password: password },
            body: JSON.stringify({ command: cmd.trim() }),
        });
        const data = await res.json();
        if (out) out.textContent = data.message || (res.ok ? "Tamamlandı." : "Hata oluştu.");
        refreshDashStatus();
    } catch (e) {
        if (out) out.textContent = "İstek gönderilemedi: " + e;
    }
}

document.addEventListener("DOMContentLoaded", () => {
    refreshDashStatus();
    setInterval(refreshDashStatus, 5000);
});


const cfgState = {};
let currentOther = "misc";

function openTab(pageId, btn) {
    document.querySelectorAll(".tab-page").forEach(el => el.classList.remove("active"));
    document.querySelectorAll(".tabs-bar .tab-btn").forEach(el => el.classList.remove("active"));
    const page = document.getElementById(pageId);
    if (page) page.classList.add("active");
    if (btn) btn.classList.add("active");
}

function selectOther(name) {
    currentOther = name;
    loadConfig(name, "editor-other", "status-other");
}

function _editorTargets(name, eid, sid) {
    const isOther = ["misc", "rsearch", "captcha", "danger"].includes(name);
    return {
        editorId: eid || (isOther ? "editor-other" : "editor-" + name),
        statusId: sid || (isOther ? "status-other" : "status-" + name),
    };
}

async function loadConfig(name, eid, sid) {
    const { editorId, statusId } = _editorTargets(name, eid, sid);
    const st = document.getElementById(statusId);
    if (st) st.textContent = "Yükleniyor...";
    try {
        const res = await fetch("/api/config/" + name, { headers: { password: password } });
        const json = await res.json();
        if (!res.ok || json.status !== "success") {
            if (st) st.textContent = json.message || "Yüklenemedi.";
            return;
        }
        cfgState[name] = { kind: json.kind, data: json.data, raw: json.kind !== "json" };
        renderConfig(name, editorId);
        if (st) st.textContent = "Yüklendi.";
    } catch (e) {
        if (st) st.textContent = "Hata: " + e;
    }
}

function toggleRaw(name) {
    const s = cfgState[name];
    if (!s || s.kind !== "json") return;
    const { editorId } = _editorTargets(name);
    if (!s.raw) {
        s.raw = true;
    } else {
        const ta = document.getElementById("raw-" + name);
        if (ta) {
            try { s.data = JSON.parse(ta.value); } catch (e) { alert("Geçersiz JSON: " + e); return; }
        }
        s.raw = false;
    }
    renderConfig(name, editorId);
}

function renderConfig(name, editorId) {
    const box = document.getElementById(editorId);
    const s = cfgState[name];
    if (!box || !s) return;
    box.innerHTML = "";
    if (s.kind !== "json" || s.raw) {
        const ta = document.createElement("textarea");
        ta.id = "raw-" + name;
        ta.className = "cfg-textarea";
        ta.value = s.kind === "json" ? JSON.stringify(s.data, null, 4) : (s.data || "");
        box.appendChild(ta);
        return;
    }
    box.appendChild(buildJsonForm(s.data, [], name));
}

function setNestedValue(obj, path, val) {
    let cur = obj;
    for (let i = 0; i < path.length - 1; i++) cur = cur[path[i]];
    cur[path[path.length - 1]] = val;
}

function buildJsonForm(obj, path, cfgName) {
    const frag = document.createDocumentFragment();
    Object.keys(obj).forEach(key => {
        const val = obj[key];
        const nextPath = path.concat(key);
        if (val !== null && typeof val === "object" && !Array.isArray(val)) {
            const det = document.createElement("details");
            det.className = "cfg-group";
            if (path.length === 0) det.open = false;
            const sum = document.createElement("summary");
            sum.textContent = key;
            det.appendChild(sum);
            det.appendChild(buildJsonForm(val, nextPath, cfgName));
            frag.appendChild(det);
        } else {
            const row = document.createElement("div");
            row.className = "cfg-row";
            const lbl = document.createElement("span");
            lbl.className = "cfg-key";
            lbl.textContent = key;
            row.appendChild(lbl);

            if (typeof val === "boolean") {
                const inp = document.createElement("input");
                inp.type = "checkbox";
                inp.checked = val;
                inp.onchange = () => setNestedValue(cfgState[cfgName].data, nextPath, inp.checked);
                row.appendChild(inp);
            } else if (typeof val === "number") {
                const inp = document.createElement("input");
                inp.type = "number";
                inp.step = "any";
                inp.className = "cfg-input";
                inp.value = val;
                inp.oninput = () => {
                    const num = inp.value === "" ? 0 : Number(inp.value);
                    setNestedValue(cfgState[cfgName].data, nextPath, num);
                };
                row.appendChild(inp);
            } else if (Array.isArray(val)) {
                const inp = document.createElement("input");
                inp.type = "text";
                inp.className = "cfg-input";
                inp.value = JSON.stringify(val);
                inp.onchange = () => {
                    try {
                        setNestedValue(cfgState[cfgName].data, nextPath, JSON.parse(inp.value));
                        inp.style.borderColor = "#3f455c";
                    } catch (e) {
                        inp.style.borderColor = "#ef4444";
                    }
                };
                row.appendChild(inp);
            } else {
                const inp = document.createElement("input");
                inp.type = "text";
                inp.className = "cfg-input";
                inp.value = val === null ? "" : String(val);
                inp.oninput = () => {
                    const newVal = (val === null && inp.value === "") ? null : inp.value;
                    setNestedValue(cfgState[cfgName].data, nextPath, newVal);
                };
                row.appendChild(inp);
            }
            frag.appendChild(row);
        }
    });
    return frag;
}

async function saveConfig(name) {
    const s = cfgState[name];
    const { statusId } = _editorTargets(name);
    const st = document.getElementById(statusId);
    if (!s) return;
    let payload = s.data;
    if (s.kind !== "json" || s.raw) {
        const ta = document.getElementById("raw-" + name);
        if (ta) payload = ta.value;
    }
    if (st) st.textContent = "Kaydediliyor...";
    try {
        const res = await fetch("/api/config/" + name, {
            method: "POST",
            headers: { "Content-Type": "application/json", password: password },
            body: JSON.stringify({ data: payload }),
        });
        const json = await res.json();
        if (st) st.textContent = json.message || (res.ok ? "Kaydedildi!" : "Hata!");
        if (res.ok && s.kind === "json" && s.raw && typeof payload === "string") {
            s.data = JSON.parse(payload);
        }
        refreshDashStatus();
    } catch (e) {
        if (st) st.textContent = "Kaydetme hatası: " + e;
    }
}
