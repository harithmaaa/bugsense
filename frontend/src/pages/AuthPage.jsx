import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth.jsx";
import Icon from "../components/Icon.jsx";
import { Logo } from "../components/Layout.jsx";
import LoginBackground from "../components/LoginBackground.jsx";

const MIN_PASSWORD = 8;

export default function AuthPage({ mode }) {
  const isRegister = mode === "register";
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    setError(null);

    if (isRegister) {
      if (!name.trim()) return setError("Enter your name.");
      if (password.length < MIN_PASSWORD) {
        return setError(`The password must be at least ${MIN_PASSWORD} characters.`);
      }
      if (password !== confirm) return setError("The two passwords do not match.");
    }

    setBusy(true);
    try {
      if (isRegister) await register(name.trim(), email.trim(), password);
      else await login(email.trim(), password);
      navigate(location.state?.from ?? "/", { replace: true });
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <main className="auth-page page-width">
      <LoginBackground />
      <div className="auth-card">
        <div className="auth-logo">
          <Logo />
        </div>
        <span className="section-kicker">{isRegister ? "CREATE ACCOUNT" : "WELCOME BACK"}</span>
        <h1>{isRegister ? "Create your account" : "Log in to BugSense"}</h1>
        <p className="auth-sub">
          {isRegister
            ? "Your scans are private. Only you can see them."
            : "Log in to see your scans and run new ones."}
        </p>

        <form onSubmit={submit} noValidate>
          {isRegister && (
            <label className="auth-field">
              <span>Name</span>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                autoComplete="name"
                maxLength={60}
                required
              />
            </label>
          )}

          <label className="auth-field">
            <span>Email</span>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="email"
              required
            />
          </label>

          <label className="auth-field">
            <span>Password</span>
            <div className="auth-password">
              <input
                type={show ? "text" : "password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete={isRegister ? "new-password" : "current-password"}
                required
              />
              <button type="button" onClick={() => setShow(!show)} aria-pressed={show}>
                {show ? "Hide" : "Show"}
              </button>
            </div>
            {isRegister && <small>At least {MIN_PASSWORD} characters.</small>}
          </label>

          {isRegister && (
            <label className="auth-field">
              <span>Confirm password</span>
              <input
                type={show ? "text" : "password"}
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
                autoComplete="new-password"
                required
              />
            </label>
          )}

          {error && (
            <p className="notice" role="alert">
              {error}
            </p>
          )}

          <button type="submit" className="btn btn-primary auth-submit" disabled={busy}>
            <span>{busy ? "Please wait..." : isRegister ? "Create account" : "Log in"}</span>
            {!busy && <Icon name="arrow" size={16} />}
          </button>
        </form>

        <p className="auth-switch">
          {isRegister ? (
            <>
              Already have an account? <Link to="/login">Log in</Link>
            </>
          ) : (
            <>
              New to BugSense? <Link to="/register">Create an account</Link>
            </>
          )}
        </p>
      </div>
    </main>
  );
}