import { useState } from "react";
import { useParams } from "react-router-dom";
import { getAiReview, getAiStatus, runAiReview } from "../api.js";
import { useApi } from "../hooks.js";

const DOTS = { High: "high-dot", Medium: "medium-dot", Low: "low-dot" };

function when(iso) {
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

// An optional second opinion from an AI model. It sits below the rule-based results and is
// always labelled, because an AI can be wrong. React shows every piece of text it gets as
// plain text, so nothing the AI writes can run as code in the page.
export default function AiReview() {
  const { id } = useParams();
  const { data: status } = useApi(() => getAiStatus(), []);
  const { data: saved, loading } = useApi(() => getAiReview(id), [id]);
  const [fresh, setFresh] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  // The site owner has not switched AI on: show nothing at all.
  if (!status?.enabled) return null;
  if (loading) return null;

  const review = fresh ?? saved?.review ?? null;

  async function handleRun() {
    setBusy(true);
    setError(null);
    try {
      const result = await runAiReview(id);
      setFresh(result.review);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="page-width ai-section" aria-labelledby="ai-heading">
      <div className="ai-card">
        <div className="ai-head">
          <div>
            <span className="section-kicker">OPTIONAL</span>
            <h2 id="ai-heading">AI second opinion</h2>
          </div>
          <span className="ai-tag">AI suggestion</span>
        </div>

        {!review && (
          <>
            <p className="ai-text">
              The checks above follow fixed rules, so they are repeatable but can only find the bug types they were
              written for. An AI model can also spot things like names that were never defined or steps in the wrong
              order. It can be wrong too, so treat its answers as hints to check.
            </p>
            <p className="ai-note">
              <strong>Privacy:</strong> pressing the button sends this scan's code to Google's Gemini service. On the free
              plan Google may use it to improve its products. Don't send private or sensitive code.
            </p>
            <button type="button" className="btn btn-primary" onClick={handleRun} disabled={busy}>
              <span>{busy ? "Checking... (up to 30 seconds)" : "Send to Gemini and check"}</span>
            </button>
            <p className="ai-limit">Up to {status.daily_limit} AI checks per day. A finished check is saved, so opening it again is free.</p>
          </>
        )}

        {error && (
          <p className="notice" role="alert">
            {error}
          </p>
        )}

        {review && (
          <>
            {review.findings.length === 0 ? (
              <p className="ai-text">
                The AI did not find anything extra. That does not prove the code is correct.
              </p>
            ) : (
              <ol className="ai-list">
                {review.findings.map((f, i) => (
                  <li key={i} className="ai-item">
                    <div className="ai-item-head">
                      <span className="ai-sev">
                        <i className={DOTS[f.severity]} />
                        {f.severity}
                      </span>
                      <b>Line {f.line}</b>
                    </div>
                    <h3>{f.title}</h3>
                    <p>{f.explanation}</p>
                    <p className="ai-fix">
                      <strong>Suggested fix:</strong> {f.fix}
                    </p>
                  </li>
                ))}
              </ol>
            )}
            <p className="ai-limit">
              Written by an AI ({review.model}) on {when(review.created_at)}. It can make mistakes, so check each point
              before you change your code.
            </p>
          </>
        )}
      </div>
    </section>
  );
}
