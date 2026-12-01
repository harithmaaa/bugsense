import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import * as api from "./api.js";

const AuthContext = createContext(null);

const LOGGED_OUT = { status: "out", user: null, error: null };

/**
 * Knows who is logged in. status is one of:
 *   "loading" (asking the server), "in", "out", or "error" (server unreachable).
 */
export function AuthProvider({ children }) {
  const [state, setState] = useState({ status: "loading", user: null, error: null });

  const check = useCallback(() => {
    setState({ status: "loading", user: null, error: null });
    api
      .getMe()
      .then(({ user }) => setState({ status: "in", user, error: null }))
      .catch((error) =>
        setState(error.status === 401 ? LOGGED_OUT : { status: "error", user: null, error }),
      );
  }, []);

  useEffect(() => {
    check();
  }, [check]);

  // Any request that comes back "not logged in" sends the person to the login page.
  useEffect(() => {
    const onUnauthorized = () => setState((s) => (s.status === "in" ? LOGGED_OUT : s));
    window.addEventListener("bugsense:unauthorized", onUnauthorized);
    return () => window.removeEventListener("bugsense:unauthorized", onUnauthorized);
  }, []);

  const value = useMemo(
    () => ({
      ...state,
      retry: check,
      async login(email, password) {
        const { user } = await api.login(email, password);
        setState({ status: "in", user, error: null });
      },
      async register(name, email, password) {
        const { user } = await api.register(name, email, password);
        setState({ status: "in", user, error: null });
      },
      async logout() {
        try {
          await api.logout();
        } catch {
          // even if the server cannot be reached, leave the app logged out
        }
        setState(LOGGED_OUT);
      },
    }),
    [state, check],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}

/** Wraps the pages that need a login. Anyone else is sent to /login. */
export function RequireAuth() {
  const { status, error, retry } = useAuth();
  const location = useLocation();

  if (status === "loading") {
    return (
      <main className="page-width inner-page">
        <p className="chart-empty">Loading...</p>
      </main>
    );
  }
  if (status === "error") {
    return (
      <main className="page-width inner-page">
        <p className="notice" role="alert">
          {error.message}
        </p>
        <p>
          <button type="button" className="btn btn-secondary" onClick={retry}>
            <span>Try again</span>
          </button>
        </p>
      </main>
    );
  }
  if (status === "out") {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  return <Outlet />;
}

/** Wraps the login and sign-up pages. Someone already logged in goes to the Scan page. */
export function GuestOnly() {
  const { status } = useAuth();
  if (status === "in") return <Navigate to="/" replace />;
  return <Outlet />;
}

/** Wraps the admin pages. A normal user is sent back to the Scan page. */
export function RequireAdmin() {
  const { user } = useAuth();
  if (!user?.is_admin) return <Navigate to="/" replace />;
  return <Outlet />;
}