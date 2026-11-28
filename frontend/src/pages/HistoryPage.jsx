import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { deleteScan, listScans } from "../api.js";
import Icon from "../components/Icon.jsx";
import { formatDate, plural } from "../format.js";
import { useApi } from "../hooks.js";

const PAGE_SIZE = 10;

function Summary({ tone, icon, label, value, note }) {
  return (
    <div>
      <span className={`summary-icon ${tone}`}>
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

export default function HistoryPage() {
  const { data, error, loading, reload } = useApi(listScans, []);
  const [query, setQuery] = useState("");
  const [show, setShow] = useState("all");
  const [page, setPage] = useState(0);
  const [actionError, setActionError] = useState(null);
  const [confirmId, setConfirmId] = useState(null);

  const scans = [...(data ?? [])].sort((a, b) => new Date(b.scanned_at) - new Date(a.scanned_at));
  const total = scans.length;
  const problems = scans.reduce((sum, s) => sum + s.total_findings, 0);
  const clean = scans.filter((s) => s.total_findings === 0).length;
  const average = total ? (problems / total).toFixed(1) : "0";

  const filtered = scans.filter((s) => {
    if (query.trim() && !s.filename.toLowerCase().includes(query.trim().toLowerCase())) return false;
    if (show === "problems") return s.total_findings > 0;
    if (show === "clean") return s.total_findings === 0;
    return true;
  });

  const pageCount = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const current = Math.min(page, pageCount - 1);
  const rows = filtered.slice(current * PAGE_SIZE, (current + 1) * PAGE_SIZE);
  const from = filtered.length ? current * PAGE_SIZE + 1 : 0;
  const to = current * PAGE_SIZE + rows.length;

  useEffect(() => {
    setPage(0);
  }, [query, show]);

  async function remove(scan) {
    setConfirmId(null);
    setActionError(null);
    try {
      await deleteScan(scan.scan_id);
      reload();
    } catch (err) {
      setActionError(err.message);
    }
  }

  return (
    <main className="page-width inner-page">
      <div className="page-heading">
        <div>
          <span className="section-kicker">YOUR ACTIVITY</span>
          <h1>Scan history</h1>
          <p>Every scan is saved here. Open one to see its results again.</p>
        </div>
        <Link to="/" className="btn btn-primary">
          <Icon name="scan" />
          <span>New scan</span>
        </Link>
      </div>

      {(error || actionError) && (
        <p className="notice" role="alert">
          {(error || { message: actionError }).message}
        </p>
      )}

      {loading && !error && <p className="chart-empty">Loading your history...</p>}

      {!loading && !error && (
        <>
          <div className="history-summary">
            <Summary tone="teal" icon="file" label="Total scans" value={total} note="Saved in your history" />
            <Summary tone="orange" icon="warning" label="Problems found" value={problems} note="Across all scans" />
            <Summary tone="green" icon="check" label="Clean scans" value={clean} note="With no problems" />
            <Summary tone="blue" icon="trend" label="Average per scan" value={average} note="Problems per scan" />
          </div>

          <section className="table-card">
            <div className="table-toolbar">
              <div className="search-box">
                <Icon name="search" size={17} />
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search by file name…"
                  aria-label="Search by file name"
                />
              </div>
              <div>
                <select value={show} onChange={(e) => setShow(e.target.value)} aria-label="Show scans">
                  <option value="all">All scans</option>
                  <option value="problems">With problems</option>
                  <option value="clean">Clean scans</option>
                </select>
              </div>
            </div>

            <div className="history-table">
              <div className="tr th hrow">
                <span>FILE</span>
                <span>SCANNED</span>
                <span>PROBLEMS</span>
                <span />
                <span />
              </div>

              {rows.map((scan) => (
                <div className="tr hrow" key={scan.scan_id}>
                  <Link className="table-file" to={`/scans/${scan.scan_id}`}>
                    <i>
                      <Icon name="file" size={17} />
                    </i>
                    <b>{scan.filename}</b>
                  </Link>
                  <span>{formatDate(scan.scanned_at)}</span>
                  <span className="mini-severities">
                    {scan.total_findings ? (
                      <i>{plural(scan.total_findings, "problem")}</i>
                    ) : (
                      <i className="ok">No problems</i>
                    )}
                  </span>
                  {confirmId === scan.scan_id ? (
                    <span className="row-confirm">
                      <button type="button" className="row-delete" onClick={() => remove(scan)}>
                        Yes, delete
                      </button>
                      <button type="button" className="row-cancel" onClick={() => setConfirmId(null)}>
                        Cancel
                      </button>
                    </span>
                  ) : (
                    <button type="button" className="row-delete" onClick={() => setConfirmId(scan.scan_id)}>
                      Delete
                    </button>
                  )}
                  <Link className="row-arrow" to={`/scans/${scan.scan_id}`} aria-label={`Open ${scan.filename}`}>
                    <Icon name="chevron" size={16} />
                  </Link>
                </div>
              ))}

              {rows.length === 0 && (
                <p className="chart-empty">
                  {total === 0 ? (
                    <>
                      No scans yet. <Link to="/">Scan some code</Link> to get started.
                    </>
                  ) : (
                    "No scans match your search."
                  )}
                </p>
              )}
            </div>

            <div className="table-foot">
              <span>
                Showing {from}–{to} of {plural(filtered.length, "scan")}
              </span>
              <div>
                <button type="button" disabled={current === 0} onClick={() => setPage(current - 1)}>
                  Previous
                </button>
                <button type="button" disabled={current >= pageCount - 1} onClick={() => setPage(current + 1)}>
                  Next
                </button>
              </div>
            </div>
          </section>
        </>
      )}
    </main>
  );
}