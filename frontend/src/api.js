// All calls to the Flask backend live here.
// In development Vite forwards /api to http://localhost:5000 (see vite.config.js),
// so the browser sees one origin and the login cookie is sent automatically.
const BASE = import.meta.env.VITE_API_URL ?? "";

const SERVER_DOWN =
  "Can't reach the BugSense server. Start the backend with: python app.py";

export class ApiError extends Error {
  constructor(message, { status = 0, syntaxError = null } = {}) {
    super(message);
    this.status = status;
    this.syntaxError = syntaxError;
  }
}

async function request(path, options) {
  let response;
  try {
    response = await fetch(BASE + path, { credentials: "same-origin", ...options });
  } catch {
    throw new ApiError(SERVER_DOWN);
  }
  if (response.status === 204) return null;

  let body = null;
  try {
    body = await response.json();
  } catch {
    // not JSON
  }

  if (!response.ok) {
    // The dev proxy answers with a non-JSON 5xx page when Flask is not running.
    if (body === null && response.status >= 500) throw new ApiError(SERVER_DOWN, { status: response.status });
    // The session ended (for example it expired): tell the app to show the login page.
    if (response.status === 401 && !path.startsWith("/api/auth/")) {
      window.dispatchEvent(new Event("bugsense:unauthorized"));
    }
    throw new ApiError(body?.error ?? `The request failed (error ${response.status}).`, {
      status: response.status,
      syntaxError: body?.syntax_error ?? null,
    });
  }
  return body;
}

const postJson = (path, data) =>
  request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });

// ---- Accounts ----
export const register = (name, email, password) => postJson("/api/auth/register", { name, email, password });
export const login = (email, password) => postJson("/api/auth/login", { email, password });
export const logout = () => request("/api/auth/logout", { method: "POST" });
export const getMe = () => request("/api/auth/me");

// ---- Scans ----
export const scanCode = (code, filename) => postJson("/api/scan", { code, filename });
export const getScan = (id) => request(`/api/scans/${id}`);
export const listScans = () => request("/api/scans");
export const deleteScan = (id) => request(`/api/scans/${id}`, { method: "DELETE" });
export const getStats = () => request("/api/stats");