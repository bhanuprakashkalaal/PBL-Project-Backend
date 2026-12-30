import { apiRequest, getCurrentUser, getPagePrefix, escapeHtml, resolveImageUrl } from "./api.js";
import { fetchHalls } from "./data.js";

export async function renderShell({ activeNav = "" } = {}) {
  const p = getPagePrefix();
  const rootPrefix = window.location.pathname.includes("/pages/") ? "../" : "./";
  const user = await getCurrentUser();

  let unreadCount = 0;
  if (user) {
    try {
      const nData = await apiRequest("/notifications/?unread=true");
      unreadCount = nData.unread_count ?? (Array.isArray(nData) ? nData.length : (nData.results || []).length);
    } catch (_) {}
  }

  const header = document.getElementById("bmh-site-header");
  if (header) {
    const authLinks = user
      ? `
        <a href="${p}notifications.html" class="${activeNav === "notifications" ? "active" : ""}">Alerts (${unreadCount})</a>
        <a href="${user.is_admin ? `${p}admin-review.html` : `${p}customer-dashboard.html`}" class="${activeNav === "dashboard" ? "active" : ""}">${escapeHtml(user.full_name || "Dashboard")}</a>
        <a href="${p}settings.html" class="${activeNav === "settings" ? "active" : ""}">Settings</a>
        <button type="button" id="bmh-logout-btn" class="bmh-btn bmh-btn-outline" style="color:#fff;border-color:rgba(255,255,255,0.35);padding:6px 12px;">Logout</button>
      `
      : `
        <a href="${p}login.html" class="${activeNav === "login" ? "active" : ""}">Login</a>
        <a href="${p}register.html" class="bmh-btn bmh-btn-primary" style="padding:7px 14px;">Sign Up</a>
      `;

    header.innerHTML = `
      <div class="bmh-container bmh-header-inner">
        <a class="bmh-brand" href="${rootPrefix}index.html">CivicSpace <span>· BookMyHall</span></a>
        <nav class="bmh-nav" aria-label="Primary Navigation">
          <a href="${p}halls.html" class="${activeNav === "halls" ? "active" : ""}">Halls</a>
          <a href="${p}smart-finder.html" class="${activeNav === "smart-finder" ? "active" : ""}">Smart Finder</a>
          <a href="${p}compare.html" class="${activeNav === "compare" ? "active" : ""}">Compare</a>
          <a href="${p}booking.html" class="${activeNav === "booking" ? "active" : ""}">Book</a>
          <a href="${p}waitlist.html" class="${activeNav === "waitlist" ? "active" : ""}">Waitlist</a>
          <a href="${p}my-bookings.html" class="${activeNav === "my-bookings" ? "active" : ""}">My Bookings</a>
          ${authLinks}
        </nav>
      </div>
    `;

    const logoutBtn = document.getElementById("bmh-logout-btn");
    if (logoutBtn) {
      logoutBtn.addEventListener("click", async () => {
        try {
          await apiRequest("/accounts/logout/", { method: "POST" });
        } catch (_) {}
        window.location.href = `${rootPrefix}index.html`;
      });
    }
  }

  const footer = document.getElementById("bmh-site-footer");
  if (footer) {
    footer.innerHTML = `
      <div class="bmh-container" style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:16px;">
        <div><strong>CivicSpace · BookMyHall</strong> — Intelligent Community Hall Booking &amp; Management System</div>
        <div>
          <a href="${p}halls.html" style="color:#fff;margin-right:14px;">Halls</a>
          <a href="${p}detailed-estimate.html" style="color:#fff;margin-right:14px;">Estimate</a>
          <a href="${p}create-invitation.html" style="color:#fff;">Invitations</a>
        </div>
      </div>
    `;
  }

  return user;
}

export async function initHomePage() {
  await renderShell({ activeNav: "home" });
  const listEl = document.getElementById("featured-halls-grid");
  if (!listEl) return;
  const p = getPagePrefix();
  try {
    const halls = await fetchHalls();
    const top = halls.slice(0, 3);
    if (!top.length) {
      listEl.innerHTML = `<p>No halls found in database yet. Seed initial halls with <code>python manage.py seed_bookmyhall</code>.</p>`;
      return;
    }
    listEl.innerHTML = top
      .map(
        (h) => `
      <article class="bmh-card">
        <div>
          <img class="bmh-card-img" src="${resolveImageUrl(h.image_url)}" alt="${escapeHtml(h.name)}" />
          <h3 style="margin:12px 0 6px;">${escapeHtml(h.name)}</h3>
          <p style="margin:0 0 8px;color:var(--bmh-muted);font-size:0.9rem;">${escapeHtml(h.location)}, ${escapeHtml(h.city)} · Up to ${h.capacity} guests</p>
          <p style="margin:0;font-weight:700;color:var(--bmh-teal);">₹${Number(h.hourly_price).toLocaleString()} / hr</p>
        </div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;">
          <a class="bmh-btn bmh-btn-outline" href="${p}hall-details.html?id=${h.id}">Details</a>
          <a class="bmh-btn bmh-btn-primary" href="${p}booking.html?hall_id=${h.id}">Book Now</a>
        </div>
      </article>
    `
      )
      .join("");
  } catch (err) {
    listEl.innerHTML = `<div class="bmh-alert bmh-alert-error">Could not load halls from backend: ${escapeHtml(err.message)}</div>`;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  if (document.getElementById("featured-halls-grid")) {
    initHomePage();
  } else if (document.getElementById("bmh-site-header") && !window.__bmhCustomInit) {
    renderShell();
  }
});
