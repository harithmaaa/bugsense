import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { scanCode } from "../api.js";

const MAX_BYTES = 1_000_000;

const EXAMPLE = `import os

DB_PASSWORD = "admin123"


def add_item(item, items=[]):
    items.append(item)
    return items


def read_config(path):
    f = open(path)
    return f.read()


def run_command(user_input):
    return eval(user_input)


def safe_divide(a, b):
    try:
        return a / b
    except:
        pass


def check_status(status):
    if status is "ready":
        return True
    return False
`;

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
  const [code, setCode] = useState("");
  const [filename, setFilename] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function handleFile(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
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
    setFilename(file.name);
    setError(null);
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (busy) return;
    if (!code.trim()) {
      setError("Paste some code or upload a .py file first.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const result = await scanCode(code, filename.trim() || "pasted_code.py");
      navigate(`/scans/${result.scan_id}`);
    } catch (err) {
      setError(describe(err));
      setBusy(false);
    }
  }

  return (
    <>
      <h1>Scan Python code</h1>
      <p className="lead">
        Paste code or upload a .py file. BugSense reads it without running it, then shows what looks
        wrong and how to fix it.
      </p>

      <form className="editor" onSubmit={handleSubmit}>
        <div className="editor-bar">
          <label className="field">
            <span>File name</span>
            <input
              type="text"
              value={filename}
              onChange={(e) => setFilename(e.target.value)}
              placeholder="pasted_code.py"
              maxLength={100}
            />
          </label>
          <label className="btn">
            Upload .py file
            <input type="file" accept=".py,text/x-python" onChange={handleFile} hidden />
          </label>
          <button
            type="button"
            className="btn"
            onClick={() => {
              setCode(EXAMPLE);
              setFilename("example.py");
              setError(null);
            }}
          >
            Try an example
          </button>
        </div>

        <textarea
          aria-label="Python code to scan"
          value={code}
          onChange={(e) => setCode(e.target.value)}
          onKeyDown={(e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === "Enter") handleSubmit(e);
          }}
          placeholder="Paste your Python code here"
          spellCheck={false}
          wrap="off"
        />

        <div className="editor-foot">
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? "Scanning..." : "Scan code"}
          </button>
          <span className="hint">Press Ctrl+Enter to scan.</span>
        </div>
      </form>

      {error && (
        <p className="notice" role="alert">
          {error}
        </p>
      )}
    </>
  );
}