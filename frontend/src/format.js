export const SEVERITIES = ["High", "Medium", "Low"];

export function formatDate(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export function countBySeverity(findings) {
  const counts = { High: 0, Medium: 0, Low: 0 };
  for (const f of findings) counts[f.severity] += 1;
  return counts;
}

export function plural(count, word) {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}