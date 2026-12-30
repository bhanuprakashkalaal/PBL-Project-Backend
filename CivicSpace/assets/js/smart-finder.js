import { apiRequest, setButtonLoading, escapeHtml, resolveImageUrl } from "./api.js";
import { renderShell } from "./app.js";

window.__bmhCustomInit = true;
const COMPARE_KEY = "bmh_compare_ids";

export async function initSmartFinder() {
  await renderShell({ activeNav: "smart-finder" });
  const form = document.getElementById("smart-finder-form");
  const resultsEl = document.getElementById("smart-finder-results");
  const dateInput = document.getElementById("sf-date");
  if (dateInput && !dateInput.value) {
    dateInput.min = new Date().toISOString().split("T")[0];
  }

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = form.querySelector("button[type='submit']");
    setButtonLoading(btn, true, "Finding Matches...");
    const facilities = Array.from(document.querySelectorAll("input[name='sf-facility']:checked")).map((cb) => cb.value);
    try {
      const data = await apiRequest("/halls/recommendations/", {
        method: "POST",
        body: {
          event_type: document.getElementById("sf-event-type").value,
          guest_count: Number(document.getElementById("sf-guests").value || 0),
          event_date: dateInput?.value || "",
          required_duration: Number(document.getElementById("sf-duration").value || 3),
          budget: document.getElementById("sf-budget").value || null,
          preferred_area: document.getElementById("sf-area").value.trim(),
          required_facilities: facilities,
          sustainability_preference: Boolean(document.getElementById("sf-eco").checked),
        },
      });
      const recs = data.recommendations || [];
      if (!recs.length) {
        resultsEl.innerHTML = `<p>No matching halls found.</p>`;
        return;
      }
      resultsEl.innerHTML = recs
        .map((r) => {
          const h = r.hall;
          return `
            <article class="bmh-card">
              <div>
                <img class="bmh-card-img" src="${resolveImageUrl(h.image_url)}" alt="${escapeHtml(h.name)}" />
                <div style="display:flex;justify-content:space-between;align-items:center;margin-top:12px;">
                  <h3 style="margin:0;">${escapeHtml(h.name)}</h3>
                  <span class="bmh-score-badge">${r.match_score}% Match</span>
                </div>
                <p style="margin:6px 0;color:var(--bmh-muted);font-size:0.9rem;">${escapeHtml(h.location)} · Cap ${h.capacity} · ₹${h.hourly_price}/hr · Est. ₹${r.estimated_rental}</p>
                <ul style="padding-left:18px;margin:8px 0;font-size:0.88rem;">
                  ${r.reasons.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}
                  ${r.warnings.map((w) => `<li style="color:var(--bmh-warning);">${escapeHtml(w)}</li>`).join("")}
                </ul>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap;">
                <a class="bmh-btn bmh-btn-primary" href="./booking.html?hall_id=${h.id}">Book</a>
                <button type="button" class="bmh-btn bmh-btn-outline sf-add-compare" data-id="${h.id}">Compare (Max 3)</button>
              </div>
            </article>
          `;
        })
        .join("");

      resultsEl.querySelectorAll(".sf-add-compare").forEach((b) => {
        b.addEventListener("click", () => {
          const id = Number(b.dataset.id);
          const list = JSON.parse(sessionStorage.getItem(COMPARE_KEY) || "[]");
          if (list.includes(id)) return alert("Already in comparison list.");
          if (list.length >= 3) return alert("You can compare up to 3 halls at a time.");
          list.push(id);
          sessionStorage.setItem(COMPARE_KEY, JSON.stringify(list));
          b.textContent = "Added to Compare";
        });
      });
    } catch (err) {
      resultsEl.innerHTML = `<div class="bmh-alert bmh-alert-error">${escapeHtml(err.message)}</div>`;
    } finally {
      setButtonLoading(btn, false);
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  if (document.getElementById("smart-finder-form")) initSmartFinder();
});
