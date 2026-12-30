function showToast(msg) {
  const el = document.getElementById("toast");
  if (!el) return;
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
}

async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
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
