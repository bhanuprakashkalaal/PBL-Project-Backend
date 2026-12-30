import { apiRequest } from "./api.js";

export async function fetchHalls(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== "") {
      qs.set(k, String(v));
    }
  });
  const query = qs.toString() ? `?${qs.toString()}` : "";
  const data = await apiRequest(`/halls/${query}`);
  return Array.isArray(data) ? data : data.results || [];
}

export async function fetchHallById(id) {
  return await apiRequest(`/halls/${id}/`);
}

export async function fetchHallAvailability(id, dateStr) {
  return await apiRequest(`/halls/${id}/availability/?date=${encodeURIComponent(dateStr)}`);
}
