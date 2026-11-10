import { useEffect, useMemo, useRef } from "react";
import { SEVERITIES } from "../format.js";

/**
 * Shows the scanned code with a line-number gutter.
 * A flagged line gets a numbered marker in the gutter. The number matches
 * the finding in the list next to it, and clicking it selects that finding.
 */
export default function CodeViewer({ code, findings, activeIndex, onSelect }) {
  const lines = useMemo(() => code.replace(/\r\n/g, "\n").split("\n"), [code]);

  const markersByLine = useMemo(() => {
    const map = new Map();
    findings.forEach((finding, index) => {
      const list = map.get(finding.line) ?? [];
      list.push({ finding, index });
      map.set(finding.line, list);
    });
    return map;
  }, [findings]);

  const rowRefs = useRef({});

  useEffect(() => {
    if (activeIndex == null) return;
    const line = findings[activeIndex]?.line;
    rowRefs.current[line]?.scrollIntoView({ block: "nearest" });
  }, [activeIndex, findings]);

  return (
    <div className="viewer" tabIndex={0} aria-label="Scanned code">
      <div className="code">
        {lines.map((text, i) => {
          const number = i + 1;
          const markers = markersByLine.get(number) ?? [];
          const worst = SEVERITIES.find((s) => markers.some((m) => m.finding.severity === s));
          const isActive = markers.some((m) => m.index === activeIndex);
          const rowClass = [
            "row",
            worst ? `row-${worst.toLowerCase()}` : "",
            isActive ? "row-active" : "",
          ]
            .filter(Boolean)
            .join(" ");

          return (
            <div
              key={number}
              className={rowClass}
              ref={(el) => {
                rowRefs.current[number] = el;
              }}
            >
              <div className="gutter">
                {markers.map(({ finding, index }) => (
                  <button
                    key={index}
                    type="button"
                    className={`mark mark-${finding.severity.toLowerCase()}`}
                    aria-pressed={index === activeIndex}
                    aria-label={`Finding ${index + 1}, ${finding.severity} severity, ${finding.rule}, line ${number}`}
                    onClick={() => onSelect(index)}
                  >
                    {index + 1}
                  </button>
                ))}
                <span className="lineno">{number}</span>
              </div>
              <code className="src">{text === "" ? " " : text}</code>
            </div>
          );
        })}
      </div>
    </div>
  );
}