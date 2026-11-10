import { Link } from "react-router-dom";
import { BarElement, CategoryScale, Chart as ChartJS, LinearScale, Tooltip } from "chart.js";
import { Bar } from "react-chartjs-2";
import { getStats } from "../api.js";
import { useApi } from "../hooks.js";
import { SEVERITIES, plural } from "../format.js";

ChartJS.register(BarElement, CategoryScale, LinearScale, Tooltip);
ChartJS.defaults.font.family = 'system-ui, "Segoe UI", sans-serif';
ChartJS.defaults.font.size = 13;
ChartJS.defaults.color = "#56666C";

// Same colours as the severity labels in styles.css.
const SEVERITY_COLOR = { High: "#B42318", Medium: "#A8500A", Low: "#2F5D9A" };
const BRAND = "#0E6B73";

function CountChart({ labels, values, colors, unit, description }) {
  const data = {
    labels,
    datasets: [{ data: values, backgroundColor: colors, borderRadius: 3, barThickness: 20 }],
  };
  const options = {
    indexAxis: "y",
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      tooltip: { callbacks: { label: (item) => `${plural(item.parsed.x, unit)}` } },
    },
    scales: {
      x: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#E3E8EA" } },
      y: { grid: { display: false } },
    },
  };
  return (
    <div className="chart-box" style={{ height: labels.length * 36 + 56 }}>
      <Bar data={data} options={options} role="img" aria-label={description} />
    </div>
  );
}

export default function DashboardPage() {
  const { data: stats, error, loading } = useApi(getStats, []);

  return (
    <>
      <h1>Dashboard</h1>

      {loading && <p className="status">Loading numbers...</p>}

      {error && (
        <p className="notice" role="alert">
          {error.message}
        </p>
      )}

      {stats && stats.total_scans === 0 && (
        <div className="empty">
          <p>The dashboard fills up after your first scan.</p>
          <Link to="/" className="btn btn-primary">
            Scan your first file
          </Link>
        </div>
      )}

      {stats && stats.total_scans > 0 && (
        <>
          <p className="lead">
            {plural(stats.total_scans, "scan")} saved, with {plural(stats.total_findings, "problem")}{" "}
            found in total.
          </p>

          <section className="chart-section">
            <h2>Problems by severity</h2>
            <CountChart
              labels={SEVERITIES}
              values={SEVERITIES.map((s) => stats.by_severity[s])}
              colors={SEVERITIES.map((s) => SEVERITY_COLOR[s])}
              unit="problem"
              description={`Problems by severity: ${SEVERITIES.map(
                (s) => `${stats.by_severity[s]} ${s.toLowerCase()}`,
              ).join(", ")}.`}
            />
          </section>

          <section className="chart-section">
            <h2>Problems by bug type</h2>
            {Object.keys(stats.by_rule).length === 0 ? (
              <p className="status">No problems found in any scan yet.</p>
            ) : (
              <CountChart
                labels={Object.keys(stats.by_rule)}
                values={Object.values(stats.by_rule)}
                colors={Object.keys(stats.by_rule).map(() => BRAND)}
                unit="problem"
                description={`Problems by bug type: ${Object.entries(stats.by_rule)
                  .map(([rule, n]) => `${rule} ${n}`)
                  .join(", ")}.`}
              />
            )}
          </section>
        </>
      )}
    </>
  );
}