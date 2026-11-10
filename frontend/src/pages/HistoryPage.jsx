import { useState } from "react";
import { Link } from "react-router-dom";
import { deleteScan, listScans } from "../api.js";
import { useApi } from "../hooks.js";
import { formatDate } from "../format.js";

export default function HistoryPage() {
  const { data: scans, error, loading, reload } = useApi(listScans, []);
  const [deleteError, setDeleteError] = useState(null);

  async function handleDelete(scan) {
    if (!window.confirm(`Delete the scan of ${scan.filename}? This cannot be undone.`)) return;
    try {
      await deleteScan(scan.scan_id);
      setDeleteError(null);
      reload();
    } catch (err) {
      setDeleteError(err.message);
    }
  }

  return (
    <>
      <h1>Scan history</h1>
      <p className="lead">Every scan is saved, so you can open it again and check how your code improves.</p>

      {loading && <p className="status">Loading scans...</p>}

      {error && (
        <p className="notice" role="alert">
          {error.message}
        </p>
      )}

      {deleteError && (
        <p className="notice" role="alert">
          {deleteError}
        </p>
      )}

      {scans && scans.length === 0 && (
        <div className="empty">
          <p>No scans yet.</p>
          <Link to="/" className="btn btn-primary">
            Scan your first file
          </Link>
        </div>
      )}

      {scans && scans.length > 0 && (
        <div className="table-wrap">
          <table className="history">
            <thead>
              <tr>
                <th scope="col">File</th>
                <th scope="col">Scanned</th>
                <th scope="col" className="num-col">
                  Problems
                </th>
                <th scope="col">
                  <span className="visually-hidden">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {scans.map((scan) => (
                <tr key={scan.scan_id}>
                  <td>
                    <Link to={`/scans/${scan.scan_id}`}>{scan.filename}</Link>
                  </td>
                  <td>{formatDate(scan.scanned_at)}</td>
                  <td className="num-col">{scan.total_findings}</td>
                  <td className="actions">
                    <button
                      type="button"
                      className="btn btn-quiet"
                      onClick={() => handleDelete(scan)}
                      aria-label={`Delete scan of ${scan.filename}`}
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}