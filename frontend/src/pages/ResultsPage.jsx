import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getScan } from "../api.js";
import { useApi } from "../hooks.js";
import { SEVERITIES, countBySeverity, formatDate, plural } from "../format.js";
import CodeViewer from "../components/CodeViewer.jsx";
import FindingList from "../components/FindingList.jsx";

function Summary({ findings }) {
  if (findings.length === 0) return null;
  const counts = countBySeverity(findings);
  const parts = SEVERITIES.filter((s) => counts[s] > 0);
  return (
    <p className="summary">
      {plural(findings.length, "problem")} found:{" "}
      {parts.map((s, i) => (
        <span key={s}>
          <span className={`sev sev-${s.toLowerCase()}`}>
            {counts[s]} {s.toLowerCase()}
          </span>
          {i < parts.length - 1 ? ", " : ""}
        </span>
      ))}
    </p>
  );
}

export default function ResultsPage() {
  const { id } = useParams();
  const { data: scan, error, loading } = useApi(() => getScan(id), [id]);
  const [active, setActive] = useState(null);

  if (loading) return <p className="status">Loading scan...</p>;

  if (error) {
    return (
      <>
        <p className="notice" role="alert">
          {error.status === 404
            ? "That scan does not exist. It may have been deleted."
            : error.message}
        </p>
        <p>
          <Link to="/history">Go to scan history</Link>
        </p>
      </>
    );
  }

  const { findings } = scan;

  return (
    <>
      <div className="results-head">
        <div>
          <h1>{scan.filename}</h1>
          <p className="meta">Scanned {formatDate(scan.scanned_at)}</p>
          <Summary findings={findings} />
        </div>
        <Link to="/" className="btn">
          Scan another file
        </Link>
      </div>

      {findings.length === 0 && (
        <p className="notice notice-good" role="status">
          No problems found. BugSense only checks for the bug types it has rules for, so a clean
          result does not prove the code is bug-free.
        </p>
      )}

      <div className={`results${findings.length === 0 ? " results-single" : ""}`}>
        <section aria-label="Code">
          <CodeViewer
            code={scan.source_code}
            findings={findings}
            activeIndex={active}
            onSelect={setActive}
          />
        </section>
        {findings.length > 0 && (
          <section aria-label="Findings" className="pane">
            <FindingList findings={findings} activeIndex={active} onSelect={setActive} />
          </section>
        )}
      </div>
    </>
  );
}