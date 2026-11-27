import { useEffect } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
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
  return (
    <header className="topbar">
      <div className="nav-wrap">
        <Link to="/" className="logo-button" aria-label="BugSense home">
          <Logo />
        </Link>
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
        </nav>
        <Button
          variant="secondary"
          icon="sparkle"
          onClick={() => navigate("/", { state: { example: true } })}
        >
          Try an example
        </Button>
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

export default function Layout() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [pathname]);

  return (
    <div className="app">
      <Header />
      <Outlet />
      <Footer />
    </div>
  );
}