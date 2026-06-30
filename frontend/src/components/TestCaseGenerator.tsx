import { useState } from "react";
import { api, GenerateTestsResponse } from "../services/api";
import SourceCitations from "./SourceCitations";

export default function TestCaseGenerator() {
  const [requirement, setRequirement] = useState("");
  const [storyKey, setStoryKey] = useState("");
  const [result, setResult] = useState<GenerateTestsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.generateTests({
        requirement_text: requirement,
        story_key: storyKey || undefined,
        count: 5,
      });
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
        <h2>Generate Test Cases from Requirements</h2>
        <textarea
          rows={4}
          placeholder="Paste requirement text or acceptance criteria"
          value={requirement}
          onChange={(e) => setRequirement(e.target.value)}
        />
        <input
          placeholder="Optional Jira story key (e.g. PROJ-101)"
          value={storyKey}
          onChange={(e) => setStoryKey(e.target.value)}
        />
        <button className="primary" disabled={loading || !requirement} onClick={run}>
          Generate Tests
        </button>
      </div>
      {error && <div className="error">{error}</div>}
      {result && (
        <>
          <div className="panel">
            <h3>Generated Test Cases ({result.test_cases.length})</h3>
            {result.test_cases.map((tc, i) => (
              <div key={i} style={{ marginBottom: "1rem" }}>
                <strong>
                  {tc.title} <small>({tc.priority})</small>
                </strong>
                <ol>
                  {tc.steps.map((step, j) => (
                    <li key={j}>{step}</li>
                  ))}
                </ol>
                <p>
                  <em>Expected:</em> {tc.expected_result}
                </p>
              </div>
            ))}
          </div>
          <SourceCitations citations={result.source_citations} />
        </>
      )}
    </div>
  );
}
