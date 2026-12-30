const API_BASE = window.BOOKMYHALL_API_BASE || "http://127.0.0.1:8000/api";

export function getAssetPrefix() {
  return window.location.pathname.includes("/pages/") ? "../" : "./";
}

export function getPagePrefix() {
  return window.location.pathname.includes("/pages/") ? "./" : "./pages/";
}

function getCookie(name) {
  const match = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
  return match ? decodeURIComponent(match[2]) : null;
}

export async function ensureCsrfToken() {
  let token = getCookie("csrftoken");
  if (!token) {
    try {
      const res = await fetch(`${API_BASE}/accounts/csrf/`, { credentials: "include" });
      if (res.ok) {
        const data = await res.json();
        token = data.csrftoken || getCookie("csrftoken");
      }
    } catch (_) {}
  }
  return token;
}

export async function apiRequest(path, { method = "GET", body = null, requireAuth = false } = {}) {
  const headers = { Accept: "application/json" };
  const opts = { method, credentials: "include", headers };

  if (body instanceof FormData) {
    opts.body = body;
  } else if (body !== null && body !== undefined) {
    headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }

  if (["POST", "PUT", "PATCH", "DELETE"].includes(method.toUpperCase())) {
    const csrf = await ensureCsrfToken();
    if (csrf) headers["X-CSRFToken"] = csrf;
  }

  const res = await fetch(`${API_BASE}${path}`, opts);
  let data = null;
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) {
    data = await res.json();
  }

  if (res.status === 401 && requireAuth) {
    const nextUrl = encodeURIComponent(window.location.pathname + window.location.search);
    window.location.href = `${getPagePrefix()}login.html?next=${nextUrl}`;
    throw new Error("Authentication required");
  }

  if (!res.ok) {
    const msg =
      data?.error ||
      data?.detail ||
      (data && typeof data === "object" ? Object.values(data).flat().join(" ") : `Request failed (${res.status})`);
    const err = new Error(msg || `Request failed (${res.status})`);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

export async function getCurrentUser() {
  try {
    return await apiRequest("/accounts/me/");
  } catch (_) {
    return null;
  }
}

export function setButtonLoading(btn, loading, loadingText = "Saving...") {
  if (!btn) return;
  if (loading) {
    btn.dataset.originalText = btn.textContent;
    btn.textContent = loadingText;
    btn.disabled = true;
    btn.setAttribute("aria-busy", "true");
  } else {
    if (btn.dataset.originalText) btn.textContent = btn.dataset.originalText;
    btn.disabled = false;
    btn.removeAttribute("aria-busy");
  }
}

export function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function resolveImageUrl(urlOrPath) {
  const prefix = getAssetPrefix();
  if (!urlOrPath) return `${prefix}assets/images/hero-hall.png`;
  if (urlOrPath.startsWith("http://") || urlOrPath.startsWith("https://")) return urlOrPath;
  const cleaned = urlOrPath.replace(/^\/+/, "").replace(/^\.\.\//, "").replace(/^\.\//, "");
  return `${prefix}${cleaned}`;
}
