import { Link } from "react-router-dom";
import { getStats, listScans } from "../api.js";
import Icon from "../components/Icon.jsx";
import { formatDate, plural } from "../format.js";
import { useApi } from "../hooks.js";
import { ruleTitle } from "../rules.js";

const MAX_POINTS = 8;

function shortDate(iso) {
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? ""
    : d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

/** Line chart of "problems found" for the most recent scans, oldest first. */
function TrendChart({ scans }) {
  const points = [...scans]
    .sort((a, b) => new Date(a.scanned_at) - new Date(b.scanned_at))
    .slice(-MAX_POINTS);

  if (points.length < 2) {
    return <p className="chart-empty">Run at least two scans to see a trend.</p>;
  }

  const top = Math.max(3, Math.ceil(Math.max(...points.map((p) => p.total_findings)) / 3) * 3);
  const labels = [top, (top * 2) / 3, top / 3, 0];
  const xy = points.map((p, i) => [
    (i / (points.length - 1)) * 600,
    190 - (p.total_findings / top) * 190,
  ]);
  const line = xy.map(([x, y], i) => `${i === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`).join(" ");

  return (
    <div className="line-chart" role="img" aria-label="Problems found in each recent scan">
      <div className="y-labels">
        {labels.map((v) => (
          <span key={v}>{v}</span>
        ))}
      </div>
      <div className="chart-area">
        <div className="grid-lines">
          <i />
          <i />
          <i />
          <i />
        </div>
        <svg viewBox="0 0 600 190" preserveAspectRatio="none">
          <defs>
            <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#0E6B73" stopOpacity=".2" />
              <stop offset="1" stopColor="#0E6B73" stopOpacity="0" />
            </linearGradient>
          </defs>
          <path className="area" d={`${line} L600 190 L0 190Z`} />
          <path className="line" d={line} />
          {xy.map(([x, y], i) => (
            <circle key={i} cx={x} cy={y} r="4" />
          ))}
        </svg>
        <div className="x-labels">
          {points.map((p) => (
            <span key={p.scan_id}>{shortDate(p.scanned_at)}</span>
          ))}
        </div>
      </div>
    </div>
  );
}

function SeverityDonut({ bySeverity, total }) {
  const high = bySeverity.High ?? 0;
  const medium = bySeverity.Medium ?? 0;
  const low = bySeverity.Low ?? 0;
  const pct = (n) => (total ? Math.round((n / total) * 100) : 0);
  const a = total ? (high / total) * 100 : 0;
  const b = total ? a + (medium / total) * 100 : 0;
  const background = total
    ? `conic-gradient(var(--high) 0 ${a}%, var(--medium) ${a}% ${b}%, var(--low) ${b}% 100%)`
    : "#293b39";

  return (
    <div className="donut-wrap">
      <div className="donut" style={{ background }}>
        <div>
          <strong>{total}</strong>
          <span>total</span>
        </div>
      </div>
      <div className="donut-legend">
        {[
          ["high-dot", "High", high],
          ["medium-dot", "Medium", medium],
          ["low-dot", "Low", low],
        ].map(([dot, name, n]) => (
          <div key={name}>
            <span>
              <i className={dot} />
              {name}
            </span>
            <b>
              {n} <small>{pct(n)}%</small>
            </b>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const stats = useApi(getStats, []);
  const scans = useApi(listScans, []);

  const error = stats.error || scans.error;
  const loading = stats.loading || scans.loading;
  const s = stats.data;
  const list = scans.data ?? [];

  const totalScans = s?.total_scans ?? 0;
  const totalFindings = s?.total_findings ?? 0;
  const bySeverity = s?.by_severity ?? {};
  const byRule = Object.entries(s?.by_rule ?? {}).sort((x, y) => y[1] - x[1]);
  const topRule = byRule[0];
  const perScan = totalScans ? (totalFindings / totalScans).toFixed(1) : "0";
  const recent = [...list]
    .sort((a, b) => new Date(b.scanned_at) - new Date(a.scanned_at))
    .slice(0, 3);

  const headline = totalScans
    ? `You have scanned ${plural(totalScans, "file")} so far.`
    : "No scans yet. Let's check some code.";
  const sub = totalScans
    ? `BugSense found ${plural(totalFindings, "problem")} in total, about ${perScan} per scan.`
    : "Paste or upload a Python file and your results will show up here.";

  return (
    <main className="page-width inner-page">
      <div className="page-heading">
        <div>
          <span className="section-kicker">OVERVIEW</span>
          <h1>Dashboard</h1>
          <p>Your scans at a glance, built from your saved history.</p>
        </div>
        <Link to="/" className="btn btn-primary">
          <Icon name="scan" />
          <span>Scan code</span>
        </Link>
      </div>

      {error && (
        <p className="notice" role="alert">
          {error.message}
        </p>
      )}

      {loading && !error && <p className="chart-empty">Loading your dashboard...</p>}

      {!loading && !error && (
        <>
          <div className="welcome-card">
            <div>
              <span>YOUR SNAPSHOT</span>
              <h2>{headline}</h2>
              <p>{sub}</p>
            </div>
            <div className="week-badge">
              <Icon name="trend" />
              <strong>{perScan}</strong>
              <span>problems per scan</span>
            </div>
          </div>

          <div className="dash-stats">
            <div className="dash-stat">
              <span>
                <Icon name="scan" />
              </span>
              <div>
                <small>Total scans</small>
                <strong>{totalScans}</strong>
                <em>Saved in your history</em>
              </div>
            </div>
            <div className="dash-stat">
              <span>
                <Icon name="bug" />
              </span>
              <div>
                <small>Problems found</small>
                <strong>{totalFindings}</strong>
                <em>Across all scans</em>
              </div>
            </div>
            <div className="dash-stat">
              <span>
                <Icon name="warning" />
              </span>
              <div>
                <small>High severity</small>
                <strong>{bySeverity.High ?? 0}</strong>
                <em className={bySeverity.High ? "warn" : ""}>
                  {bySeverity.High ? "Fix these first" : "None found"}
                </em>
              </div>
            </div>
            <div className="dash-stat">
              <span>
                <Icon name="trend" />
              </span>
              <div>
                <small>Most common problem</small>
                <strong className="stat-text">{topRule ? ruleTitle(topRule[0]) : "None yet"}</strong>
                <em>{topRule ? `${plural(topRule[1], "time")} found` : "Scan some code"}</em>
              </div>
            </div>
          </div>

          <div className="dashboard-grid">
            <section className="chart-card">
              <div className="card-head">
                <div>
                  <h2>Problems over time</h2>
                  <p>Problems found in your most recent scans</p>
                </div>
              </div>
              <TrendChart scans={list} />
            </section>

            <section className="issues-card">
              <div className="card-head">
                <div>
                  <h2>Problems by severity</h2>
                  <p>All saved scans</p>
                </div>
              </div>
              <SeverityDonut bySeverity={bySeverity} total={totalFindings} />
              {byRule.length > 0 && (
                <div className="rule-bars">
                  {byRule.slice(0, 3).map(([rule, n]) => (
                    <div className="resolved-bar" key={rule}>
                      <div>
                        <span>{ruleTitle(rule)}</span>
                        <b>{n}</b>
                      </div>
                      <i>
                        <em style={{ width: `${(n / byRule[0][1]) * 100}%` }} />
                      </i>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="recent-card">
              <div className="card-head">
                <div>
                  <h2>Recent scans</h2>
                  <p>Your latest analysis activity</p>
                </div>
                <Link to="/history">
                  View all <Icon name="arrow" size={15} />
                </Link>
              </div>
              {recent.length === 0 && <p className="chart-empty">No scans yet.</p>}
              {recent.map((scan) => (
                <Link className="recent-row" key={scan.scan_id} to={`/scans/${scan.scan_id}`}>
                  <span className="table-file">
                    <i>
                      <Icon name="file" size={17} />
                    </i>
                    <span>
                      <b>{scan.filename}</b>
                      <small>{formatDate(scan.scanned_at)}</small>
                    </span>
                  </span>
                  <span className="mini-severities">
                    <i>{scan.total_findings ? plural(scan.total_findings, "problem") : "No problems"}</i>
                  </span>
                  <Icon name="chevron" size={16} />
                </Link>
              ))}
            </section>

            <section className="learning-card">
              <span className="feature-icon">
                <Icon name="sparkle" />
              </span>
              <div>
                <span className="section-kicker">LEARNING TIP</span>
                <h3>Avoid mutable default arguments</h3>
                <p>
                  A default like <code>users=[]</code> is created once and shared by every call, so
                  changes leak between calls. Use <code>None</code> and create the list inside the
                  function.
                </p>
                <a
                  href="https://docs.python.org/3/faq/programming.html#why-are-default-values-shared-between-objects"
                  target="_blank"
                  rel="noreferrer"
                >
                  Read the Python guide <Icon name="arrow" size={14} />
                </a>
              </div>
            </section>
          </div>
        </>
      )}
    </main>
  );
}