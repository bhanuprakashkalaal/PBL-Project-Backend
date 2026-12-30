import { apiRequest, setButtonLoading, escapeHtml } from "./api.js";
import { fetchHalls } from "./data.js";
import { renderShell } from "./app.js";

window.__bmhCustomInit = true;

const MIN_HOURS = 4;
const MAX_HOURS = 8;
const OPEN_MINUTES = 6 * 60;   // 06:00 AM
const CLOSE_MINUTES = 22 * 60; // 10:00 PM

function todayIso() {
  return new Date().toISOString().split("T")[0];
}

function toMinutes(timeStr) {
  if (!timeStr) return null;
  const [h, m] = String(timeStr).split(":").map(Number);
  if (Number.isNaN(h) || Number.isNaN(m)) return null;
  return h * 60 + m;
}

function toHHMM(totalMins) {
  const h = Math.floor(totalMins / 60);
  const m = totalMins % 60;
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
}

function format12h(totalMins) {
  const h24 = Math.floor(totalMins / 60);
  const m = totalMins % 60;
  const suffix = h24 >= 12 ? "PM" : "AM";
  const h12 = h24 % 12 === 0 ? 12 : h24 % 12;
  return `${String(h12).padStart(2, "0")}:${String(m).padStart(2, "0")} ${suffix}`;
}

function hasOverlap(startA, endA, startB, endB) {
  return startA < endB && endA > startB;
}

function buildSlotsForDuration(durationHours, existingBookings = []) {
  const durMins = durationHours * 60;
  const slots = [];

  for (let startMins = OPEN_MINUTES; startMins + durMins <= CLOSE_MINUTES; startMins += 60) {
    const endMins = startMins + durMins;
    const conflictBooking = existingBookings.find((b) => {
      const st = String(b.status || "").toUpperCase();
      if (["CANCELLED", "REJECTED", "EXPIRED"].includes(st)) return false;
      const bStart = toMinutes(b.start_time);
      const bEnd = toMinutes(b.end_time);
      if (bStart === null || bEnd === null) return false;
      return hasOverlap(startMins, endMins, bStart, bEnd);
    });

    slots.push({
      start_time: toHHMM(startMins),
      end_time: toHHMM(endMins),
      label_12h: `${format12h(startMins)} – ${format12h(endMins)}`,
      duration_hours: durationHours,
      available: !conflictBooking,
      conflict_status: conflictBooking ? conflictBooking.status : null,
    });
  }
  return slots;
}

async function fetchDayBookings(hallId, dateVal) {
  try {
    const res = await apiRequest(`/bookings/?hall=${encodeURIComponent(hallId)}&date=${encodeURIComponent(dateVal)}`);
    if (Array.isArray(res)) return res;
    return Array.isArray(res?.results) ? res.results : [];
  } catch {
    return [];
  }
}

export async function initAvailabilityPage() {
  await renderShell({ activeNav: "booking" });

  const hallSelect = document.getElementById("booking-hall-select");
  const dateInput = document.getElementById("booking-date-input");
  const durationSelect = document.getElementById("booking-duration-select");
  const slotsContainer = document.getElementById("availability-slots");
  const statusMsg = document.getElementById("availability-status");
  const continueBtn = document.getElementById("continue-to-form-btn");
  const waitlistBtn = document.getElementById("auto-waitlist-btn");

  const params = new URLSearchParams(window.location.search);
  const presetHall = params.get("hall_id");
  const presetDate = params.get("date");

  const today = todayIso();
  if (dateInput) {
    dateInput.min = today;
    dateInput.value = presetDate && presetDate >= today ? presetDate : today;
  }

  let selectedSlot = null;

  const halls = await fetchHalls();
  if (hallSelect) {
    hallSelect.innerHTML = halls
      .map((h) => `<option value="${h.id}" data-rate="${h.hourly_price}" ${String(h.id) === String(presetHall) ? "selected" : ""}>${escapeHtml(h.name)} (${escapeHtml(h.location)} — ₹${h.hourly_price}/hr)</option>`)
      .join("");
  }

  async function renderSlots() {
    if (!hallSelect || !dateInput || !durationSelect || !slotsContainer) return;
    const hallId = hallSelect.value;
    const dateVal = dateInput.value;
    const durationHours = Math.min(MAX_HOURS, Math.max(MIN_HOURS, Number(durationSelect.value) || MIN_HOURS));
    const rate = Number(hallSelect.selectedOptions?.[0]?.dataset?.rate || 2000);

    selectedSlot = null;
    if (continueBtn) continueBtn.disabled = true;
    if (waitlistBtn) waitlistBtn.disabled = true;
    slotsContainer.innerHTML = `<p>Loading real-time ${durationHours}-hour slots...</p>`;
    if (statusMsg) statusMsg.textContent = "";

    const existing = await fetchDayBookings(hallId, dateVal);
    const slots = buildSlotsForDuration(durationHours, existing);

    slotsContainer.innerHTML = slots
      .map((s) => {
        const estRental = s.duration_hours * rate;
        return `
          <button
            type="button"
            class="bmh-slot ${s.available ? "available" : "booked"}"
            data-start="${s.start_time}"
            data-end="${s.end_time}"
            data-hours="${s.duration_hours}"
            data-available="${s.available ? "1" : "0"}"
          >
            <div><strong>${s.label_12h}</strong> (${s.duration_hours}h)</div>
            <small>${s.available ? `Available · Est. ₹${estRental.toLocaleString("en-IN")}` : "Booked — Click to Join Waitlist"}</small>
          </button>
        `;
      })
      .join("");

    slotsContainer.querySelectorAll(".bmh-slot").forEach((btn) => {
      btn.addEventListener("click", () => {
        slotsContainer.querySelectorAll(".bmh-slot").forEach((b) => b.classList.remove("selected"));
        btn.classList.add("selected");

        const isAvail = btn.dataset.available === "1";
        selectedSlot = {
          start_time: btn.dataset.start,
          end_time: btn.dataset.end,
          duration_hours: Number(btn.dataset.hours),
          available: isAvail,
        };

        if (isAvail) {
          if (continueBtn) continueBtn.disabled = false;
          if (waitlistBtn) waitlistBtn.disabled = true;
          if (statusMsg) {
            statusMsg.textContent = `Selected available ${selectedSlot.duration_hours}h slot: ${selectedSlot.start_time} – ${selectedSlot.end_time} on ${dateVal}.`;
          }
        } else {
          // Automatically switch action to Waitlist when a booked slot is selected
          if (continueBtn) continueBtn.disabled = true;
          if (waitlistBtn) waitlistBtn.disabled = false;
          if (statusMsg) {
            statusMsg.textContent = `${selectedSlot.start_time} – ${selectedSlot.end_time} is already booked. Click "Join Waitlist Automatically" to queue for this slot.`;
          }
        }
      });
    });
  }

  hallSelect?.addEventListener("change", renderSlots);
  dateInput?.addEventListener("change", renderSlots);
  durationSelect?.addEventListener("change", renderSlots);

  continueBtn?.addEventListener("click", () => {
    if (!selectedSlot || !selectedSlot.available) return;
    const url = new URL("./booking-form.html", window.location.href);
    url.searchParams.set("hall_id", hallSelect.value);
    url.searchParams.set("date", dateInput.value);
    url.searchParams.set("start_time", selectedSlot.start_time);
    url.searchParams.set("duration_hours", String(selectedSlot.duration_hours));
    url.searchParams.set("end_time", selectedSlot.end_time);
    window.location.href = url.toString();
  });

  waitlistBtn?.addEventListener("click", async () => {
    if (!selectedSlot) return;
    setButtonLoading(waitlistBtn, true, "Joining Waitlist...");
    try {
      await apiRequest("/waitlists/", {
        method: "POST",
        requireAuth: true,
        body: {
          hall: Number(hallSelect.value),
          hall_id: Number(hallSelect.value),
          date: dateInput.value,
          event_date: dateInput.value,
          start_time: selectedSlot.start_time,
          end_time: selectedSlot.end_time,
          duration_hours: selectedSlot.duration_hours,
        },
      });
      if (statusMsg) {
        statusMsg.textContent = `Added to Waitlist for ${dateInput.value} (${selectedSlot.start_time} – ${selectedSlot.end_time}, ${selectedSlot.duration_hours}h).`;
      }
      window.location.href = "./waitlist.html";
    } catch (err) {
      if (statusMsg) statusMsg.textContent = `Waitlist error: ${err.message}`;
    } finally {
      setButtonLoading(waitlistBtn, false);
    }
  });

  await renderSlots();
}

export async function initBookingFormPage() {
  const user = await renderShell({ activeNav: "booking" });
  const params = new URLSearchParams(window.location.search);

  const form = document.getElementById("booking-submit-form");
  const hallSelect = document.getElementById("bf-hall");
  const dateInput = document.getElementById("bf-date");
  const startInput = document.getElementById("bf-start");
  const durationSelect = document.getElementById("bf-duration");
  const endInput = document.getElementById("bf-end");
  const estimateBox = document.getElementById("bf-estimate-box");
  const alertBox = document.getElementById("bf-alert");

  const halls = await fetchHalls();
  if (hallSelect) {
    hallSelect.innerHTML = halls
      .map((h) => `<option value="${h.id}" data-rate="${h.hourly_price}">${escapeHtml(h.name)} (₹${h.hourly_price}/hr)</option>`)
      .join("");
    if (params.get("hall_id")) hallSelect.value = params.get("hall_id");
  }

  if (dateInput) {
    dateInput.min = todayIso();
    dateInput.value = params.get("date") || todayIso();
  }

  const initHours = Math.min(MAX_HOURS, Math.max(MIN_HOURS, Number(params.get("duration_hours")) || MIN_HOURS));
  if (durationSelect) durationSelect.value = String(initHours);
  if (startInput) startInput.value = params.get("start_time") || "09:00";

  function syncEndTimeFromStartAndDuration() {
    const startMins = toMinutes(startInput?.value);
    const hours = Math.min(MAX_HOURS, Math.max(MIN_HOURS, Number(durationSelect?.value) || MIN_HOURS));
    if (durationSelect) durationSelect.value = String(hours);

    if (startMins !== null && endInput) {
      const clampedStart = Math.max(OPEN_MINUTES, Math.min(CLOSE_MINUTES - hours * 60, startMins));
      if (clampedStart !== startMins && startInput) {
        startInput.value = toHHMM(clampedStart);
      }
      endInput.value = toHHMM(clampedStart + hours * 60);
    }
    return hours;
  }

  if (user) {
    const nameEl = document.getElementById("bf-contact-name");
    const emailEl = document.getElementById("bf-contact-email");
    const phoneEl = document.getElementById("bf-contact-phone");
    if (nameEl && !nameEl.value) nameEl.value = user.full_name || "";
    if (emailEl && !emailEl.value) emailEl.value = user.email || "";
    if (phoneEl && !phoneEl.value) phoneEl.value = user.phone_number || "";
  }

  async function refreshEstimate() {
    const hours = syncEndTimeFromStartAndDuration();
    if (!estimateBox || !hallSelect || !dateInput || !startInput || !endInput) return;

    try {
      const data = await apiRequest("/bookings/estimate/", {
        method: "POST",
        body: {
          hall_id: Number(hallSelect.value),
          event_date: dateInput.value,
          start_time: startInput.value,
          end_time: endInput.value,
          include_equipment: Boolean(document.getElementById("bf-equipment")?.checked),
        },
      });
      estimateBox.innerHTML = `
        <p><strong>Duration:</strong> ${data.hours ?? hours} hrs · <strong>Rental:</strong> ₹${data.rental_amount}</p>
        <p><strong>Additional Charges:</strong> ₹${data.additional_charges} (Cleaning ₹${data.cleaning_fee} + Equipment ₹${data.equipment_fee})</p>
        <p><strong>Tax (18%):</strong> ₹${data.tax_amount} · <strong>Refundable Deposit:</strong> ₹${data.deposit_amount}</p>
        <p style="font-size:1.05rem;"><strong>Total Payable:</strong> ₹${data.total_amount}</p>
      `;
    } catch (err) {
      const rate = Number(hallSelect.selectedOptions?.[0]?.dataset?.rate || 2000);
      const rental = hours * rate;
      const equip = document.getElementById("bf-equipment")?.checked ? hours * 500 : 0;
      estimateBox.innerHTML = `
        <p><strong>Duration:</strong> ${hours} hrs (${startInput.value} – ${endInput.value})</p>
        <p><strong>Estimated Rental + AV:</strong> ₹${(rental + equip).toLocaleString("en-IN")}</p>
        <p style="color:var(--bmh-muted);"><small>${escapeHtml(err.message)}</small></p>
      `;
    }
  }

  [hallSelect, dateInput, startInput, durationSelect, document.getElementById("bf-equipment")].forEach((el) => {
    el?.addEventListener("change", refreshEstimate);
  });
  await refreshEstimate();

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (alertBox) alertBox.innerHTML = "";
    const hours = syncEndTimeFromStartAndDuration();

    if (hours < MIN_HOURS || hours > MAX_HOURS) {
      if (alertBox) {
        alertBox.innerHTML = `<div class="bmh-alert bmh-alert-error">Booking duration must be between ${MIN_HOURS} and ${MAX_HOURS} hours.</div>`;
      }
      return;
    }

    const submitBtn = form.querySelector("button[type='submit']");
    setButtonLoading(submitBtn, true, "Checking Availability...");

    const payload = {
      hall_id: Number(hallSelect.value),
      event_name: document.getElementById("bf-event-name").value.trim(),
      event_type: document.getElementById("bf-event-type").value.trim() || "Community Event",
      event_date: dateInput.value,
      start_time: startInput.value,
      end_time: endInput.value,
      guest_count: Number(document.getElementById("bf-guests").value),
      contact_name: document.getElementById("bf-contact-name").value.trim(),
      contact_phone: document.getElementById("bf-contact-phone").value.trim(),
      contact_email: document.getElementById("bf-contact-email").value.trim(),
      special_requirements: document.getElementById("bf-requirements").value.trim(),
      include_equipment: Boolean(document.getElementById("bf-equipment")?.checked),
    };

    try {
            const booking = await apiRequest("/bookings/", { method: "POST", body: payload, requireAuth: true });
      if (booking?.waitlisted) {
        if (alertBox) {
          alertBox.innerHTML = `<div class="bmh-alert">${escapeHtml(booking.message || "Slot was already booked; automatically added to the Waitlist.")} Redirecting to Waitlist...</div>`;
        }
        setTimeout(() => {
          window.location.href = "./waitlist.html";
        }, 900);
        return;
      }
      window.location.href = `./payment.html?booking_id=${booking.id}`;

    } catch (err) {
      // Automatically convert conflicting/unavailable slot booking into a waitlist entry
      const msg = String(err?.message || "").toLowerCase();
      const isConflict = err?.status === 409 || msg.includes("conflict") || msg.includes("already booked") || msg.includes("unavailable") || msg.includes("overlap");

      if (isConflict) {
        try {
          await apiRequest("/waitlists/", {
            method: "POST",
            requireAuth: true,
            body: {
              hall: Number(hallSelect.value),
              hall_id: Number(hallSelect.value),
              date: dateInput.value,
              event_date: dateInput.value,
              start_time: startInput.value,
              end_time: endInput.value,
              duration_hours: hours,
            },
          });
          if (alertBox) {
            alertBox.innerHTML = `<div class="bmh-alert">This ${hours}-hour slot was already taken, so your request was <strong>automatically converted to the Waitlist</strong>. Redirecting to Waitlist...</div>`;
          }
          setTimeout(() => {
            window.location.href = "./waitlist.html";
          }, 900);
          return;
        } catch (waitErr) {
          if (alertBox) {
            alertBox.innerHTML = `<div class="bmh-alert bmh-alert-error">Slot unavailable and waitlist failed: ${escapeHtml(waitErr.message)}</div>`;
          }
        }
      } else if (alertBox) {
        alertBox.innerHTML = `<div class="bmh-alert bmh-alert-error">${escapeHtml(err.message)}</div>`;
      }
    } finally {
      setButtonLoading(submitBtn, false);
    }
  });
}
