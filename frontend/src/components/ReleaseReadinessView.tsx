import { useState } from "react";
import { api, ReleaseReadinessResponse } from "../services/api";

export default function ReleaseReadinessView() {
  const [release, setRelease] = useState("");
  const [project, setProject] = useState("");
  const [result, setResult] = useState<ReleaseReadinessResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.releaseReadiness({ release, project });
      setResult(data);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <div className="panel">
        <h2>Release Readiness Summary</h2>
        <div className="grid-2">
          <input placeholder="Release name" value={release} onChange={(e) => setRelease(e.target.value)} />
          <input placeholder="Project key" value={project} onChange={(e) => setProject(e.target.value)} />
        </div>
        <button className="primary" disabled={loading || !release} onClick={run}>
          Generate Summary
        </button>
      </div>
      {error && <div className="error">{error}</div>}
      {result && (
        <div className="panel">
          <h3>
            {result.release} — {result.readiness_score.toFixed(0)}% ready
          </h3>
          <p className="answer">{result.summary}</p>
          <ul>
            <li>Open bugs: {result.open_bugs}</li>
            <li>Critical bugs: {result.critical_bugs}</li>
            <li>Stories without tests: {result.stories_without_tests}</li>
          </ul>
          {result.blockers.length > 0 && (
            <>
              <h4>Blockers</h4>
              <ul>
                {result.blockers.map((b) => (
                  <li key={b}>{b}</li>
                ))}
              </ul>
            </>
          )}
          <h4>Recommendations</h4>
          <ul>
            {result.recommendations.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
