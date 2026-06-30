import { useState } from "react";
import { api, TraceabilityResponse } from "../services/api";

export default function TraceabilityView() {
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<TraceabilityResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.traceability({ query });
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
        <h2>Requirement → Story → Test Traceability</h2>
        <input
          placeholder="Requirement ID, story key, or natural language query"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <button className="primary" disabled={loading} onClick={run}>
          Map Traceability
        </button>
      </div>
      {error && <div className="error">{error}</div>}
      {result && (
        <div className="panel">
          {result.requirement && (
            <p>
              <strong>Requirement:</strong> {result.requirement.title} ({result.requirement.key})
            </p>
          )}
          <h3>Stories ({result.stories.length})</h3>
          <ul>
            {result.stories.map((s) => (
              <li key={s.key}>
                {s.key}: {s.title}
              </li>
            ))}
          </ul>
          <h3>Test Cases ({result.test_cases.length})</h3>
          <ul>
            {result.test_cases.map((t) => (
              <li key={t.key}>
                {t.key}: {t.title}
              </li>
            ))}
          </ul>
          {result.gaps.length > 0 && (
            <>
              <h3>Gaps</h3>
              <ul>
                {result.gaps.map((g) => (
                  <li key={g}>{g}</li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
    </div>
  );
}
