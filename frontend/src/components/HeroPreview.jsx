import { highlight } from "../highlight.jsx";
import { EXAMPLE_CODE, EXAMPLE_NAME } from "../example.js";

// Worst severity per flagged line of the example, from a real BugSense scan.
const FLAGS = { 1: "high", 4: "medium", 5: "medium", 7: "medium", 8: "high" };

export default function HeroPreview() {
  const lines = EXAMPLE_CODE.split("\n").slice(0, 10);
  return (
    <div className="code-preview compact">
      <div className="code-head">
        <div className="traffic">
          <i />
          <i />
          <i />
        </div>
        <span>{EXAMPLE_NAME}</span>
        <span className="python-pill">Python</span>
      </div>
      <div className="code-body">
        {lines.map((line, i) => {
          const level = FLAGS[i + 1];
          return (
            <div className={level ? `flagged flag-${level}` : ""} key={i}>
              <span className="line-no">{i + 1}</span>
              <code>{line === "" ? " " : highlight(line)}</code>
              {level && (
                <span className={`inline-flag ${level}`}>
                  {level[0].toUpperCase() + level.slice(1)}
                </span>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}