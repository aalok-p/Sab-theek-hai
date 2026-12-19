import mock from "./mock/dashboard.json";

/**
 * One JSON endpoint: GET /dashboard?family=<id>&k=<token>.
 * With no VITE_API_URL (or no family in the URL) the page uses mock data so it
 * can be built before the API exists.
 */
export async function fetchDashboard(family, token) {
  const base = import.meta.env.VITE_API_URL;
  if (!base || !family) {
    return { data: mock, source: "mock" };
  }
  const url = `${base.replace(/\/$/, "")}/dashboard?family=${encodeURIComponent(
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
