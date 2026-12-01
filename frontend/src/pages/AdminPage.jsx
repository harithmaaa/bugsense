import { useState } from "react";
import { downloadAdminReport, getAdminOverview } from "../api.js";
import Icon from "../components/Icon.jsx";
import { useApi } from "../hooks.js";

const SEVERITIES = ["High", "Medium", "Low"];
const DOTS = { High: "high-dot", Medium: "medium-dot", Low: "low-dot" };
const COLORS = { High: "#b42318", Medium: "#a8500a", Low: "#2f5d9a" };

function nice(rule) {
  const text = rule.replace(/-/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function percent(part, total) {
  return total === 0 ? 0 : Math.round((part / total) * 100);
}

function day(iso) {
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

function dateTime(iso) {
  return iso ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "Never";
}

function ScansPerDay({ days }) {
  const top = Math.max(3, Math.ceil(Math.max(...days.map((d) => d.scans)) / 3) * 3);
  const n = days.length;
  const coords = days.map((d, i) => [(i * 600) / (n - 1), 190 - (d.scans / top) * 190]);
  const line = coords.map(([x, y], i) => `${i === 0 ? "M" : "L"}${x} ${y}`).join(" ");
  const area = `${line} L600 190 L0 190Z`;
  // Label every third day so the labels do not crowd.
  return (
    <div className="line-chart">
      <div className="y-labels">
        <span>{top}</span>
        <span>{(top * 2) / 3}</span>
        <span>{top / 3}</span>
        <span>0</span>
      </div>
      <div className="chart-area">
        <div className="grid-lines">
          <i />
          <i />
          <i />
          <i />
        </div>
        <svg
          viewBox="0 0 600 190"
          preserveAspectRatio="none"
          role="img"
          aria-label={`Scans per day for the last ${n} days: ${days.map((d) => d.scans).join(", ")}`}
        >
          <defs>
            <linearGradient id="adminFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#0E6B73" stopOpacity=".2" />
              <stop offset="1" stopColor="#0E6B73" stopOpacity="0" />
            </linearGradient>
          </defs>
          <path className="area" d={area} style={{ fill: "url(#adminFill)" }} />
          <path className="line" d={line} />
          {coords.map(([x, y], i) => (
            <circle key={i} cx={x} cy={y} r="3" />
          ))}
        </svg>
        <div className="x-labels">
          {days.map((d, i) => (
            <span key={d.date}>{i % 3 === 0 || i === n - 1 ? day(d.date) : ""}</span>
          ))}
        </div>
      </div>
    </div>
  );
}

function Donut({ bySeverity, total }) {
  let from = 0;
  const stops = SEVERITIES.map((s) => {
    const to = from + percent(bySeverity[s], total);
    const part = `${COLORS[s]} ${from}% ${to}%`;
    from = to;
    return part;
  });
  const background = total === 0 ? "#293b39" : `conic-gradient(${stops.join(", ")})`;
  return (
    <div className="donut-wrap">
      <div className="donut" style={{ background }}>
        <div>
          <strong>{total}</strong>
          <span>total</span>
        </div>
      </div>
      <div className="donut-legend">
        {SEVERITIES.map((s) => (
          <div key={s}>
            <span>
              <i className={DOTS[s]} />
              {s}
            </span>
            <b>
              {bySeverity[s]} <small>{percent(bySeverity[s], total)}%</small>
            </b>
          </div>
        ))}
      </div>
    </div>
  );
}

function Stat({ icon, label, value, note }) {
  return (
    <div className="dash-stat">
      <span>
        <Icon name={icon} />
      </span>
      <div>
        <small>{label}</small>
        <strong>{value}</strong>
        <em>{note}</em>
      </div>
    </div>
  );
}

export default function AdminPage() {
  const { data: o, error, loading } = useApi(() => getAdminOverview(), []);
  const [downloading, setDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState(null);
  const [saved, setSaved] = useState(null);

  async function handleDownload() {
    setDownloading(true);
    setDownloadError(null);
    setSaved(null);
    try {
      setSaved(await downloadAdminReport());
    } catch (e) {
      setDownloadError(e.message);
    } finally {
      setDownloading(false);
    }
  }

  const topRule = o?.top_rules[0];

  return (
    <main className="page-width inner-page">
      <div className="page-heading">
        <div>
          <span className="section-kicker">ADMIN</span>
          <h1>System overview</h1>
          <p>Totals for everyone using BugSense. Scanned code is never shown here.</p>
        </div>
        <button type="button" className="btn btn-primary" onClick={handleDownload} disabled={!o || downloading}>
          <Icon name="download" />
          <span>{downloading ? "Preparing..." : "Download report (CSV)"}</span>
        </button>
      </div>

      {loading && <p className="dash-status">Loading the numbers...</p>}
      {error && (
        <p className="notice" role="alert">
          {error.message}
        </p>
      )}
      {downloadError && (
        <p className="notice" role="alert">
          {downloadError}
        </p>
      )}
      {saved && <p className="dash-status">Saved {saved}. Check your Downloads folder.</p>}

      {o && (
        <>
          <div className="dash-stats">
            <Stat icon="file" label="Registered users" value={o.total_users} note={`${o.new_users_7d} new in the last 7 days`} />
            <Stat icon="scan" label="Total scans" value={o.total_scans} note={`${o.scans_7d} in the last 7 days`} />
            <Stat icon="bug" label="Problems found" value={o.total_findings} note={`${o.avg_findings_per_scan} per scan on average`} />
            <Stat
              icon="warning"
              label="High severity"
              value={o.by_severity.High}
              note={topRule ? `Most common: ${nice(topRule.rule)}` : "No problems yet"}
            />
          </div>

          <div className="dashboard-grid">
            <section className="chart-card">
              <div className="card-head">
                <div>
                  <h2>Scans per day</h2>
                  <p>All users, last {o.scans_per_day.length} days</p>
                </div>
              </div>
              <ScansPerDay days={o.scans_per_day} />
            </section>

            <section className="issues-card">
              <div className="card-head">
                <div>
                  <h2>Problems by severity</h2>
                  <p>All users, all scans</p>
                </div>
              </div>
              <Donut bySeverity={o.by_severity} total={o.total_findings} />
              {o.top_rules.length > 0 && (
                <div className="resolved-bar">
                  <div>
                    <span>Most common bug types</span>
                  </div>
                  {o.top_rules.slice(0, 5).map((r) => (
                    <div key={r.rule} className="rule-row">
                      <div>
                        <span>{nice(r.rule)}</span>
                        <b>{r.count}</b>
                      </div>
                      <i>
                        <em style={{ width: `${percent(r.count, o.top_rules[0].count)}%` }} />
                      </i>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="recent-card">
              <div className="card-head">
                <div>
                  <h2>Users</h2>
                  <p>Account names and scan counts only</p>
                </div>
              </div>
              <div className="admin-table-wrap">
                <table className="admin-table">
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>Email</th>
                      <th>Joined</th>
                      <th>Scans</th>
                      <th>Last scan</th>
                    </tr>
                  </thead>
                  <tbody>
                    {o.users.map((u) => (
                      <tr key={u.user_id}>
                        <td>
                          {u.name}
                          {u.is_admin ? <span className="admin-tag">Admin</span> : null}
                        </td>
                        <td>{u.email}</td>
                        <td>{dateTime(u.created_at)}</td>
                        <td>{u.scan_count}</td>
                        <td>{dateTime(u.last_scan)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        </>
      )}
    </main>
  );
}