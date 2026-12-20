import mock from "./mock/dashboard.json";

function requiredEnv(name) {
  const value = import.meta.env[name];
  if (!value) {
    throw new Error(`${name} is not set. Configure the dashboard environment before using it.`);
  }
  return value;
}

/**
 * One JSON endpoint: GET /dashboard?family=<id>&k=<token>.
 * With no family in the URL the page uses mock data for the explicit demo flow.
 */
export async function fetchDashboard(family, token) {
  const base = apiBase();
  if (!family) {
    return { data: mock, source: "mock" };
  }
  const url = `${base}/dashboard?family=${encodeURIComponent(
    family
  )}&k=${encodeURIComponent(token || "")}`;
  const response = await fetch(url);
  if (response.status === 403) {
    throw new Error("This link is not valid any more.");
  }
  if (!response.ok) {
    throw new Error("Could not load the dashboard right now.");
  }
  return { data: await response.json(), source: "live" };
}

function apiBase() {
  return requiredEnv("VITE_API_URL").replace(/\/$/, "");
}

function familyUrl(path, family, token) {
  const base = apiBase();
  if (!family) throw new Error("Family id is missing from this request.");
  const query = new URLSearchParams({ family });
  if (token) query.set("k", token);
  return `${base}${path}?${query.toString()}`;
}

async function request(path, { method = "GET", family, token, body } = {}) {
  const base = apiBase();
  const url = path === "/family" && method === "POST" ? `${base}/family` : familyUrl(path, family, token);
  const response = await fetch(url, {
    method,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { "x-dashboard-token": token } : {}),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (response.status === 403) throw new Error("This link is not valid any more.");
  if (!response.ok) throw new Error(data.error || "Could not save right now.");
  if (!data || typeof data !== "object") {
    throw new Error("The server returned an empty response.");
  }
  return data;
}

export function fetchFamily(family, token) {
  return request("/family", { family, token });
}

export function createFamily(payload) {
  return request("/family", { method: "POST", body: payload });
}

export function createMember(family, token, member) {
  return request("/members", { method: "POST", family, token, body: member });
}

export function updateMember(family, token, member) {
  return request("/members", { method: "PUT", family, token, body: member });
}

export function deleteMember(family, token, id) {
  return request("/members", { method: "DELETE", family, token, body: { id } });
}

export function ackAlert(family, token, alertId, by) {
  return request("/alerts/ack", { method: "POST", family, token, body: { alert_id: alertId, by } });
}

export function patchSettings(family, token, payload) {
  return request("/settings", { method: "PATCH", family, token, body: payload });
}

export function requestTestCheckin(family, token, parentId) {
  return request("/checkin/test", {
    method: "POST",
    family,
    token,
    body: parentId ? { parent_id: parentId } : {},
  });
}

export function telegramBotUrl(start) {
  const base = requiredEnv("VITE_TELEGRAM_BOT_URL");
  const url = new URL(base);
  if (start) url.searchParams.set("start", start);
  return url.toString();
}

export function dashboardLink(family, token) {
  const base = apiBase();
  if (!family) return window.location.href;
  return `${base}/dashboard?family=${encodeURIComponent(family)}&k=${encodeURIComponent(
    token || ""
  )}`;
}

export async function fetchWeather(lat = 15.8497, lon = 74.4977) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 7000);
  try {
    const response = await fetch(
      `https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=temperature_2m,apparent_temperature,wind_speed_10m`,
      { signal: controller.signal, cache: "no-store" }
    );
    if (!response.ok) throw new Error("weather unavailable");
    const data = await response.json();
    const current = data?.current;
    if (!current) throw new Error("weather unavailable");
    const temp = Math.round(current.temperature_2m);
    const feels = Math.round(current.apparent_temperature);
    const wind = Math.round(current.wind_speed_10m);
    return {
      temp,
      feels,
      wind,
      safe: temp >= 15 && wind <= 20,
      summary: temp >= 15 ? "Pleasant winter sun" : "Chilly winter air",
    };
  } finally {
    clearTimeout(timer);
  }
}

const geocodeCache = new Map();

async function geocodeCity(city) {
  const query = String(city || "").trim();
  if (!query) return null;
  const cacheKey = query.toLowerCase();
  if (geocodeCache.has(cacheKey)) return geocodeCache.get(cacheKey);

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 7000);
  try {
    const response = await fetch(
      `https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(query)}&count=1&language=en&format=json`,
      { signal: controller.signal, cache: "no-store" }
    );
    if (!response.ok) throw new Error("location lookup failed");
    const data = await response.json();
    const place = data?.results?.[0];
    if (!place) throw new Error(`Could not find ${query}`);
    const result = {
      latitude: place.latitude,
      longitude: place.longitude,
      name: place.name,
      admin1: place.admin1,
      country: place.country,
    };
    geocodeCache.set(cacheKey, result);
    return result;
  } finally {
    clearTimeout(timer);
  }
}

/** Resolve a member's city/area and fetch its current real-time weather. */
export async function fetchWeatherForCity(city) {
  const place = await geocodeCity(city);
  if (!place) return fetchWeather();
  const weather = await fetchWeather(place.latitude, place.longitude);
  return {
    ...weather,
    city: place.name,
    place: [place.name, place.admin1, place.country].filter(Boolean).join(", "),
    latitude: place.latitude,
    longitude: place.longitude,
  };
}

export async function copyText(text) {
  if (!navigator.clipboard?.writeText) {
    throw new Error("Clipboard is not available in this browser.");
  }
  await navigator.clipboard.writeText(text);
  return true;
}
