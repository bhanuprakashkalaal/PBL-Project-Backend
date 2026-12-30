import { apiRequest, escapeHtml } from "./api.js";
import { fetchHalls } from "./data.js";
import { renderShell } from "./app.js";

window.__bmhCustomInit = true;
const COMPARE_KEY = "bmh_compare_ids";

export async function initComparePage() {
  await renderShell({ activeNav: "compare" });
  const selector = document.getElementById("compare-hall-select");
  const addBtn = document.getElementById("compare-add-btn");
  const container = document.getElementById("compare-table-container");
  const hoursInput = document.getElementById("compare-hours");

  const allHalls = await fetchHalls();
  if (selector) {
    selector.innerHTML = allHalls.map((h) => `<option value="${h.id}">${escapeHtml(h.name)} (${escapeHtml(h.location)})</option>`).join("");
  }

  let selectedIds = JSON.parse(sessionStorage.getItem(COMPARE_KEY) || "[]");
  if (!selectedIds.length && allHalls.length) {
    selectedIds = allHalls.slice(0, Math.min(2, allHalls.length)).map((h) => h.id);
    sessionStorage.setItem(COMPARE_KEY, JSON.stringify(selectedIds));
  }

  async function renderComparison() {
    if (!container) return;
    const hours = Math.max(1, Number(hoursInput?.value || 4));
    const halls = allHalls.filter((h) => selectedIds.includes(h.id)).slice(0, 3);
    if (!halls.length) {
      container.innerHTML = `<p>Select up to 3 halls to compare.</p>`;
      return;
    }

    const estMap = {};
    const sampleDate = new Date(Date.now() + 86400000 * 3).toISOString().split("T")[0];
    for (const h of halls) {
      try {
        estMap[h.id] = await apiRequest("/bookings/estimate/", {
          method: "POST",
          body: {
            hall_id: h.id,
            event_date: sampleDate,
            start_time: "10:00",
            end_time: `${String(10 + Math.min(hours, 10)).padStart(2, "0")}:00`,
          },
        });
      } catch (_) {
        estMap[h.id] = null;
      }
    }

    container.innerHTML = `
      <div class="bmh-table-wrap">
        <table class="bmh-compare-table">
          <thead>
            <tr>
              <th>Attribute</th>
              ${halls.map((h) => `<th>${escapeHtml(h.name)} <button type="button" class="bmh-btn bmh-btn-outline rem-cmp" data-id="${h.id}" style="padding:3px 8px;font-size:0.78rem;margin-left:6px;">Remove</button></th>`).join("")}
            </tr>
          </thead>
          <tbody>
            <tr><td><strong>Location</strong></td>${halls.map((h) => `<td>${escapeHtml(h.location)}, ${escapeHtml(h.city)}</td>`).join("")}</tr>
            <tr><td><strong>Capacity</strong></td>${halls.map((h) => `<td>${h.capacity} guests</td>`).join("")}</tr>
            <tr><td><strong>Hourly Price</strong></td>${halls.map((h) => `<td>₹${Number(h.hourly_price).toLocaleString()} / hr (Min ${h.min_booking_hours}h)</td>`).join("")}</tr>
            <tr><td><strong>Facilities</strong></td>${halls.map((h) => `<td>${escapeHtml((h.facilities || []).join(", ") || "Standard")}</td>`).join("")}</tr>
            <tr><td><strong>Accessibility</strong></td>${halls.map((h) => `<td>${escapeHtml(h.accessibility_info || "Standard access")}</td>`).join("")}</tr>
            <tr><td><strong>Sustainability</strong></td>${halls.map((h) => `<td>Eco Score: ${h.eco_score}/100 — ${escapeHtml(h.sustainability_info || "")}</td>`).join("")}</tr>
            <tr><td><strong>Est. Rental</strong></td>${halls.map((h) => `<td>${estMap[h.id] ? `₹${estMap[h.id].rental_amount}` : "—"}</td>`).join("")}</tr>
            <tr><td><strong>Tax &amp; Charges</strong></td>${halls.map((h) => `<td>${estMap[h.id] ? `Charges ₹${estMap[h.id].additional_charges} + Tax ₹${estMap[h.id].tax_amount}` : "—"}</td>`).join("")}</tr>
            <tr><td><strong>Refundable Deposit</strong></td>${halls.map((h) => `<td>${estMap[h.id] ? `₹${estMap[h.id].deposit_amount}` : "—"}</td>`).join("")}</tr>
            <tr><td><strong>Action</strong></td>${halls.map((h) => `<td><a class="bmh-btn bmh-btn-primary" href="./booking.html?hall_id=${h.id}">Book This Hall</a></td>`).join("")}</tr>
          </tbody>
        </table>
      </div>
    `;

    container.querySelectorAll(".rem-cmp").forEach((b) => {
      b.addEventListener("click", () => {
        selectedIds = selectedIds.filter((x) => x !== Number(b.dataset.id));
        sessionStorage.setItem(COMPARE_KEY, JSON.stringify(selectedIds));
        renderComparison();
      });
    });
  }

  addBtn?.addEventListener("click", () => {
    const id = Number(selector.value);
    if (selectedIds.includes(id)) return;
    if (selectedIds.length >= 3) return alert("Maximum 3 halls can be compared.");
    selectedIds.push(id);
    sessionStorage.setItem(COMPARE_KEY, JSON.stringify(selectedIds));
    renderComparison();
  });

  hoursInput?.addEventListener("change", renderComparison);
  await renderComparison();
}

document.addEventListener("DOMContentLoaded", () => {
  if (document.getElementById("compare-table-container")) initComparePage();
});
