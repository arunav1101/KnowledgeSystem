import { useState } from "react";
import { api, GapAnalysisResponse } from "../services/api";

export default function GapAnalysisView() {
  const [release, setRelease] = useState("");
  const [project, setProject] = useState("");
  const [result, setResult] = useState<GapAnalysisResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.gapAnalysis({ release, project });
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
        <h2>Test Coverage Gap Analysis</h2>
        <div className="grid-2">
          <input placeholder="Release (e.g. 2.1)" value={release} onChange={(e) => setRelease(e.target.value)} />
          <input placeholder="Project key" value={project} onChange={(e) => setProject(e.target.value)} />
        </div>
        <button className="primary" disabled={loading} onClick={run}>
          Analyze Gaps
        </button>
      </div>
      {error && <div className="error">{error}</div>}
      {result && (
        <div className="panel">
          <p>
            Total: {result.total_stories} · Covered: {result.covered} · Partial: {result.partial} · Missing:{" "}
            {result.missing}
          </p>
          <table>
            <thead>
              <tr>
                <th>Story</th>
                <th>Coverage</th>
                <th>Linked Tests</th>
                <th>Recommendation</th>
              </tr>
            </thead>
            <tbody>
              {result.items.map((item) => (
                <tr key={item.story_key}>
                  <td>
                    {item.story_key}: {item.story_title}
                  </td>
                  <td>
                    <span className={`badge ${item.test_coverage}`}>{item.test_coverage}</span>
                  </td>
                  <td>{item.linked_tests.join(", ") || "—"}</td>
                  <td>{item.recommendation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
