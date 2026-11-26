const BASE = "/api";

let token = null;
let onUnauthorizedCb = null;

export function setAuthToken(t) {
  token = t;
  if (t) localStorage.setItem("jr_token", t);
  else localStorage.removeItem("jr_token");
}

export function getStoredToken() {
  return localStorage.getItem("jr_token");
}

export function onUnauthorized(cb) {
  onUnauthorizedCb = cb;
}

const ANONYMOUS_PATHS = ["/auth/login", "/auth/register", "/auth/demo-login"];

async function request(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(`${BASE}${path}`, { ...options, headers });

  // A 401 on login/register is the server's genuine answer ("wrong
  // password" / login required) - not a stale session - so it must
  // surface the real detail instead of being swallowed by the generic
  // "session expired" handling below.
  if (res.status === 401 && !ANONYMOUS_PATHS.includes(path)) {
    onUnauthorizedCb?.();
    throw new Error("Session expired. Please sign in again.");
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }

  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  health: () => request("/health"),

  register: (email, password, name) =>
    request("/auth/register", { method: "POST", body: JSON.stringify({ email, password, name }) }),

  login: (email, password) =>
    request("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),

  demoLogin: () => request("/auth/demo-login", { method: "POST", body: "{}" }),

  logout: () => request("/auth/logout", { method: "POST" }),

  me: () => request("/auth/me"),

  getTopology: () => request("/network/topology"),

  getMetrics: () => request("/models/metrics"),

  runSimulation: (params) => request("/simulate/run", { method: "POST", body: JSON.stringify(params) }),
};
