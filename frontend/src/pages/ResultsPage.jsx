import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getScan } from "../api.js";
import Icon from "../components/Icon.jsx";
import { SEVERITIES, countBySeverity, formatDate, healthScore, plural } from "../format.js";
import { highlight } from "../highlight.jsx";
import { useApi } from "../hooks.js";
import { RULES, ruleTitle } from "../rules.js";

const FILTERS = ["All findings", "Security", "Reliability"];

function SeverityBadge({ level }) {
  const icon = level === "High" ? "warning" : "info";
  return (
    <span className={`severity ${level.toLowerCase()}`}>
      <Icon name={icon} size={14} />
      {level}
    </span>
  );
}

function verdict(score, total) {
  if (total === 0) {
    return [
      "No problems found",
      "BugSense checked for 7 common problems and found none. That does not prove the code is bug-free.",
    ];
  }
  const title =
    score >= 90
      ? "Looking good"
      : score >= 70
        ? "Good start, with room to improve"
        : score >= 40
          ? "Needs some attention"
          : "Needs work";
  return [title, null];
}

function FindingCard({ finding, open, onToggle, sourceLines }) {
  const level = finding.severity;
  const text = sourceLines[finding.line - 1] ?? "";
  return (
    <article className={`finding ${open ? "open" : ""}`}>
      <button className="finding-summary" onClick={onToggle} aria-expanded={open}>
        <span className={`finding-icon ${level.toLowerCase()}`}>
          <Icon name={level === "High" ? "warning" : "info"} />
        </span>
        <span className="finding-title">
          <span>
            <SeverityBadge level={level} />
            <b>Line {finding.line}</b>
          </span>
          <strong>{ruleTitle(finding.rule)}</strong>
          <small>{finding.rule}</small>
        </span>
        <span className="expand">
          <Icon name="chevron" />
        </span>
      </button>
      {open && (
        <div className="finding-detail">
          <p>{finding.message}</p>
          <div className="fix-label">
            <Icon name="sparkle" size={15} />
            <strong>Suggested fix</strong>
            <span>{finding.suggestion}</span>
          </div>
          <div className="finding-code">
            <span className="line-no">{finding.line}</span>
            <code>{text.trim() === "" ? " " : highlight(text)}</code>
          </div>
        </div>
      )}
    </article>
  );
}

function ResultsView({ scan }) {
  const [filter, setFilter] = useState(FILTERS[0]);
  const [openKey, setOpenKey] = useState(0);
  const [activeLine, setActiveLine] = useState(null);
  const [copied, setCopied] = useState(false);
  const rowRefs = useRef({});

  const sourceLines = scan.source_code.replace(/\r\n/g, "\n").split("\n");
  if (sourceLines.length > 1 && sourceLines[sourceLines.length - 1] === "") sourceLines.pop();

  const findings = [...scan.findings]
    .sort(
      (a, b) =>
        SEVERITIES.indexOf(a.severity) - SEVERITIES.indexOf(b.severity) || a.line - b.line,
    )
    .map((f, id) => ({ ...f, id }));
  const counts = countBySeverity(findings);
  const score = healthScore(counts);
  const [headline, cleanText] = verdict(score, findings.length);
  const ringColor = score >= 70 ? "#28a0a0" : score >= 40 ? "#d98a3d" : "#dc5b50";

  const shown = findings.filter(
    (f) => filter === "All findings" || (RULES[f.rule]?.category ?? "Reliability") === filter,
  );

  // Worst severity on each flagged line, for the source panel.
  const worstByLine = new Map();
  for (const f of findings) {
    if (!worstByLine.has(f.line)) worstByLine.set(f.line, f.severity); // findings are sorted worst first
  }

  useEffect(() => {
    if (activeLine != null) rowRefs.current[activeLine]?.scrollIntoView({ block: "nearest" });
  }, [activeLine]);

  function toggle(finding) {
    const opening = openKey !== finding.id;
    setOpenKey(opening ? finding.id : null);
    setActiveLine(opening ? finding.line : null);
  }

  async function copyCode() {
    try {
      await navigator.clipboard.writeText(scan.source_code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // clipboard not available; ignore
    }
  }

  return (
    <main className="results-page page-width">
      <div className="crumb">
        <Link to="/">Scan</Link>
        <Icon name="chevron" size={14} />
        <span>{scan.filename}</span>
      </div>

      <div className="results-title">
        <div className="file-title">
          <span>
            <Icon name="file" size={22} />
          </span>
          <div>
            <h1>{scan.filename}</h1>
            <p>
              Scanned {formatDate(scan.scanned_at)} · {plural(sourceLines.length, "line")} · Python
            </p>
          </div>
        </div>
        <div className="result-actions">
          <Link to="/history" className="btn btn-secondary">
            <Icon name="clock" />
            <span>History</span>
          </Link>
          <Link to="/" className="btn btn-primary">
            <Icon name="scan" />
            <span>New scan</span>
          </Link>
        </div>
      </div>

      <div className="result-layout">
        <section className="result-main">
          <div className="score-card">
            <div
              className="score-ring"
              style={{ background: `conic-gradient(${ringColor} 0 ${score}%, #293b39 ${score}%)` }}
            >
              <div>
                <strong>{score}</strong>
                <span>/ 100</span>
              </div>
            </div>
            <div className="score-copy">
              <span className="section-kicker">CODE HEALTH</span>
              <h2>{headline}</h2>
              <p>
                {cleanText ??
                  `We found ${plural(findings.length, "problem")}. ${
                    counts.High
                      ? "Fix the High-severity ones first, then work through the rest."
                      : "Work through them from the top of the list."
                  }`}
              </p>
              <p className="score-note">
                The score is a BugSense estimate: 100 minus 15 per High, 7 per Medium and 3 per Low.
              </p>
            </div>
            <div className="severity-stats">
              {SEVERITIES.map((level) => (
                <div key={level}>
                  <strong>{counts[level]}</strong>
                  <SeverityBadge level={level} />
                </div>
              ))}
            </div>
          </div>

          <div className="findings-head">
            <div>
              <h2>
                Findings <span>{findings.length}</span>
              </h2>
              <p>Ordered by severity, then line number</p>
            </div>
            <div className="filter-row">
              {FILTERS.map((name) => (
                <button
                  key={name}
                  className={filter === name ? "active" : ""}
                  onClick={() => setFilter(name)}
                >
                  {name}
                </button>
              ))}
            </div>
          </div>

          <div className="finding-list">
            {shown.map((f) => (
              <FindingCard
                key={f.id}
                finding={f}
                open={openKey === f.id}
                onToggle={() => toggle(f)}
                sourceLines={sourceLines}
              />
            ))}
            {shown.length === 0 && (
              <p className="chart-empty">
                {findings.length === 0 ? "Nothing to fix here." : "No findings in this group."}
              </p>
            )}
          </div>
        </section>

        <aside className="code-aside">
          <div className="aside-head">
            <div>
              <Icon name="code" />
              <span>Source code</span>
            </div>
            <button type="button" title="Copy code" onClick={copyCode}>
              <Icon name={copied ? "check" : "copy"} size={16} />
            </button>
          </div>
          <div className="code-preview">
            <div className="code-body source-scroll">
              {sourceLines.map((text, i) => {
                const n = i + 1;
                const level = worstByLine.get(n);
                const cls = [
                  level ? `flagged flag-${level.toLowerCase()}` : "",
                  n === activeLine ? "active" : "",
                ]
                  .filter(Boolean)
                  .join(" ");
                return (
                  <div
                    className={cls}
                    key={n}
                    ref={(el) => {
                      rowRefs.current[n] = el;
                    }}
                  >
                    <span className="line-no">{n}</span>
                    <code>{text === "" ? " " : highlight(text)}</code>
                    {level && <span className={`inline-flag ${level.toLowerCase()}`}>{level}</span>}
                  </div>
                );
              })}
            </div>
          </div>
          <div className="legend">
            <span>
              <i className="high-dot" /> High
            </span>
            <span>
              <i className="medium-dot" /> Medium
            </span>
            <span>
              <i className="low-dot" /> Low
            </span>
          </div>
        </aside>
      </div>
    </main>
  );
}

export default function ResultsPage() {
  const { id } = useParams();
  const { data, error, loading } = useApi(() => getScan(id), [id]);

  if (loading) {
    return (
      <main className="results-page page-width">
        <p className="chart-empty">Loading results...</p>
      </main>
    );
  }
  if (error) {
    return (
      <main className="results-page page-width">
        <p className="notice" role="alert">
          {error.message}
        </p>
        <p>
          <Link to="/history">Back to history</Link>
        </p>
      </main>
    );
  }
  return <ResultsView scan={data} />;
}