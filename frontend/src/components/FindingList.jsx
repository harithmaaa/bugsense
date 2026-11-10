import { useEffect, useRef } from "react";

export default function FindingList({ findings, activeIndex, onSelect }) {
  const itemRefs = useRef({});

  useEffect(() => {
    if (activeIndex == null) return;
    itemRefs.current[activeIndex]?.scrollIntoView({ block: "nearest" });
  }, [activeIndex]);

  return (
    <ol className="findings">
      {findings.map((finding, index) => {
        const severity = finding.severity.toLowerCase();
        return (
          <li
            key={index}
            className={`finding finding-${severity}${index === activeIndex ? " finding-active" : ""}`}
            ref={(el) => {
              itemRefs.current[index] = el;
            }}
          >
            <button
              type="button"
              className="finding-head"
              aria-pressed={index === activeIndex}
              onClick={() => onSelect(index)}
            >
              <span className="finding-num">{index + 1}</span>
              <span className="finding-rule">{finding.rule}</span>
              <span className={`sev sev-${severity}`}>{finding.severity}</span>
              <span className="finding-line">line {finding.line}</span>
            </button>
            <div className="finding-body">
              <p>{finding.message}</p>
              <p>
                <strong>Fix:</strong> {finding.suggestion}
              </p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}