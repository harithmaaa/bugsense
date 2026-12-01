import { useEffect, useRef } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth.jsx";
import Icon from "./Icon.jsx";

export function Logo() {
  return (
    <div className="logo">
      <span className="logo-mark">
        <Icon name="shield" size={25} />
      </span>
      <span>BugSense</span>
    </div>
  );
}

export function Button({
  children,
  variant = "primary",
  icon,
  trailing,
  onClick,
  type = "button",
  disabled = false,
}) {
  return (
    <button className={`btn btn-${variant}`} onClick={onClick} type={type} disabled={disabled}>
      {icon && <Icon name={icon} />}
      <span>{children}</span>
      {trailing && <Icon name={trailing} size={16} />}
    </button>
  );
}

function NavItem({ to, active, children }) {
  return (
    <Link to={to} className={active ? "active" : ""} aria-current={active ? "page" : undefined}>
      {children}
    </Link>
  );
}

function Header() {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const { status, user, logout } = useAuth();
  const loggedIn = status === "in";

  async function handleLogout() {
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <header className="topbar">
      <div className="nav-wrap">
        <Link to={loggedIn ? "/" : "/login"} className="logo-button" aria-label="BugSense home">
          <Logo />
        </Link>

        {loggedIn && (
          <nav aria-label="Main">
            <NavItem to="/" active={pathname === "/" || pathname.startsWith("/scans/")}>
              Scan
            </NavItem>
            <NavItem to="/history" active={pathname.startsWith("/history")}>
              History
            </NavItem>
            <NavItem to="/dashboard" active={pathname.startsWith("/dashboard")}>
              Dashboard
            </NavItem>
            {user.is_admin && (
              <NavItem to="/admin" active={pathname.startsWith("/admin")}>
                Admin
              </NavItem>
            )}
          </nav>
        )}

        <div className="nav-actions">
          {loggedIn ? (
            <>
              <Button
                variant="secondary"
                icon="sparkle"
                onClick={() => navigate("/", { state: { example: true } })}
              >
                Try an example
              </Button>
              <span className="user-chip" title={user.email}>
                <i>{user.name.charAt(0).toUpperCase()}</i>
                <b>{user.name.split(" ")[0]}</b>
              </span>
              <Button variant="secondary" icon="logout" onClick={handleLogout}>
                Log out
              </Button>
            </>
          ) : (
            status !== "loading" && (
              <>
                <Link to="/login" className="btn btn-secondary">
                  <span>Log in</span>
                </Link>
                <Link to="/register" className="btn btn-primary">
                  <span>Sign up</span>
                </Link>
              </>
            )
          )}
        </div>
      </div>
    </header>
  );
}

function Footer() {
  return (
    <footer>
      <div className="footer-inner">
        <div>
          <Logo />
          <p>Find bugs before they find you. Safe, fast static analysis for Python.</p>
        </div>
        <div className="footer-links">
          <Link to="/">Scan</Link>
          <Link to="/history">History</Link>
          <Link to="/dashboard">Dashboard</Link>
          <a href="https://github.com/harithmaaa/bugsense" target="_blank" rel="noreferrer">
            GitHub
          </a>
        </div>
        <div className="project-note">Built as a university project</div>
      </div>
    </footer>
  );
}

// The "magnetic" background: two soft glows drift toward the mouse pointer.
// The page only sets CSS variables, and styles.css does the moving.
const RESTING = {
  "--pointer-x": "50vw",
  "--pointer-y": "45vh",
  "--magnetic-x": "0px",
  "--magnetic-y": "0px",
  "--magnetic-x-reverse": "0px",
  "--magnetic-y-reverse": "0px",
};

export default function Layout() {
  const { pathname } = useLocation();
  const appRef = useRef(null);
  const onAuthPage = pathname === "/login" || pathname === "/register";

  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [pathname]);

  function setVars(vars) {
    const style = appRef.current?.style;
    if (!style) return;
    for (const [name, value] of Object.entries(vars)) style.setProperty(name, value);
  }

  function handlePointerMove(event) {
    if (!onAuthPage || event.pointerType === "touch") return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const xRatio = event.clientX / window.innerWidth - 0.5;
    const yRatio = event.clientY / window.innerHeight - 0.5;
    setVars({
      "--pointer-x": `${event.clientX}px`,
      "--pointer-y": `${event.clientY}px`,
      "--magnetic-x": `${xRatio * 44}px`,
      "--magnetic-y": `${yRatio * 36}px`,
      "--magnetic-x-reverse": `${xRatio * -28}px`,
      "--magnetic-y-reverse": `${yRatio * -22}px`,
    });
  }

  return (
    <div
      ref={appRef}
      className="app"
      onPointerMove={handlePointerMove}
      onPointerLeave={() => setVars(RESTING)}
    >
      {onAuthPage && (
        <div className="magnetic-backdrop" aria-hidden="true">
          <i />
          <i />
        </div>
      )}
      <Header />
      <Outlet />
      <Footer />
    </div>
  );
}