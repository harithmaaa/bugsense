import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { scanCode } from "../api.js";
import Icon from "../components/Icon.jsx";
import HeroPreview from "../components/HeroPreview.jsx";
import { Button } from "../components/Layout.jsx";
import { EXAMPLE_CODE, EXAMPLE_NAME } from "../example.js";

const MAX_BYTES = 1_000_000;

function FeatureCard({ icon, title, children }) {
  return (
    <div className="feature-card">
      <span className="feature-icon">
        <Icon name={icon} />
      </span>
      <div>
        <h3>{title}</h3>
        <p>{children}</p>
      </div>
    </div>
  );
}

function describe(err) {
  if (err.syntaxError) {
    const { line, message } = err.syntaxError;
    const where = line ? `on line ${line}` : "in the code";
    return `The code has a syntax error ${where}: ${message}. Fix it and scan again.`;
  }
  return err.message;
}

export default function ScanPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const inputRef = useRef(null);
  const [mode, setMode] = useState("paste");
  const [code, setCode] = useState("");
  const [fileName, setFileName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  // The "Try an example" button in the top bar sends us here with state.
  useEffect(() => {
    if (location.state?.example) {
      setCode(EXAMPLE_CODE);
      setFileName(EXAMPLE_NAME);
      setMode("paste");
      setError(null);
    }
  }, [location.key, location.state]);

  async function readFile(file) {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".py")) {
      setError("Only .py files can be scanned.");
      return;
    }
    if (file.size > MAX_BYTES) {
      setError("That file is too large. The limit is 1 MB.");
      return;
    }
    setCode(await file.text());
    setFileName(file.name);
    setError(null);
  }

  async function handleScan() {
    if (busy) return;
    if (!code.trim()) {
      setError("Paste some code or upload a .py file first.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const result = await scanCode(code, fileName.trim() || "pasted_code.py");
      navigate(`/scans/${result.scan_id}`);
    } catch (err) {
      setError(describe(err));
      setBusy(false);
    }
  }

  const lineCount = code ? code.split("\n").length : 0;

  return (
    <main>
      <section className="hero">
        <div className="hero-pattern" />
        <div className="hero-grid page-width">
          <div className="hero-copy">
            <div className="eyebrow">
              <Icon name="sparkle" size={15} /> Static analysis, made simple
            </div>
            <h1>
              Catch Python bugs
              <br />
              <span>before they catch you.</span>
            </h1>
            <p>
              BugSense finds security flaws, reliability issues, and risky patterns in your Python
              code, without ever running it.
            </p>
            <div className="hero-points">
              <span>
                <Icon name="check" size={16} /> No setup required
              </span>
              <span>
                <Icon name="check" size={16} /> Never runs your code
              </span>
              <span>
                <Icon name="check" size={16} /> Results in seconds
              </span>
            </div>
          </div>
          <HeroPreview />
        </div>
      </section>

      <section className="scan-section page-width">
        <div className="section-heading">
          <div>
            <span className="section-kicker">START A SCAN</span>
            <h2>Check your Python code</h2>
            <p>Paste your code below or upload a Python file. We’ll do the rest.</p>
          </div>
          <span className="safe-note">
            <Icon name="lock" size={15} /> Your code is never executed
          </span>
        </div>

        <div className="scanner-card">
          <div className="tabs">
            <button className={mode === "paste" ? "active" : ""} onClick={() => setMode("paste")}>
              <Icon name="code" /> Paste code
            </button>
            <button className={mode === "upload" ? "active" : ""} onClick={() => setMode("upload")}>
              <Icon name="upload" /> Upload file
            </button>
          </div>

          {mode === "paste" ? (
            <div className="editor-wrap">
              <div className="editor-toolbar">
                <span>
                  <i className="status-dot" /> Python
                </span>
                <input
                  className="file-name-input"
                  type="text"
                  value={fileName}
                  onChange={(e) => setFileName(e.target.value)}
                  placeholder="File name (optional)"
                  maxLength={100}
                  aria-label="File name"
                />
                <span>{lineCount} lines</span>
              </div>
              <textarea
                value={code}
                onChange={(e) => setCode(e.target.value)}
                onKeyDown={(e) => {
                  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") handleScan();
                }}
                placeholder="Paste your Python code here"
                spellCheck={false}
                aria-label="Python code editor"
              />
            </div>
          ) : (
            <>
              <input
                ref={inputRef}
                hidden
                type="file"
                accept=".py"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  e.target.value = "";
                  readFile(file);
                }}
              />
              <button
                type="button"
                className="upload-zone"
                onClick={() => inputRef.current?.click()}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  readFile(e.dataTransfer.files?.[0]);
                }}
              >
                <span className="upload-icon">
                  <Icon name="upload" size={24} />
                </span>
                <strong>{fileName || "Drop your .py file here"}</strong>
                <span>{fileName ? "Ready to scan" : "or click to browse · Maximum 1 MB"}</span>
              </button>
            </>
          )}

          <div className="scan-actions">
            <span>
              <Icon name="info" size={16} /> Your code is never executed. Each scan is saved to your
              history.
            </span>
            <Button icon="scan" trailing="arrow" onClick={handleScan} disabled={busy}>
              {busy ? "Scanning..." : "Analyze code"}
            </Button>
          </div>
        </div>

        {error && (
          <p className="notice" role="alert">
            {error}
          </p>
        )}
      </section>

      <section className="how page-width">
        <div className="section-title-center">
          <span className="section-kicker">WHY BUGSENSE</span>
          <h2>A clearer way to improve your code</h2>
          <p>Actionable guidance, built for developers who are still learning.</p>
        </div>
        <div className="features">
          <FeatureCard icon="zap" title="Instant feedback">
            Get a complete scan in seconds, with no environment or dependencies to configure.
          </FeatureCard>
          <FeatureCard icon="lock" title="Security focused">
            Spot hardcoded secrets, unsafe eval and exec calls, and risky error handling.
          </FeatureCard>
          <FeatureCard icon="code" title="Fixes you can use">
            Every finding explains what went wrong and suggests a safer way to write it.
          </FeatureCard>
        </div>
      </section>
    </main>
  );
}