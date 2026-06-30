import type { SourceCitation } from "../services/api";

interface Props {
  citations: SourceCitation[];
}

export default function SourceCitations({ citations }: Props) {
  if (!citations.length) return null;

  return (
    <div className="panel">
      <h2>Sources ({citations.length})</h2>
      <ul className="citation-list">
        {citations.map((c) => (
          <li key={c.chunk_id}>
            <strong>{c.issue_key || c.test_case_id || c.title || c.source_name}</strong>
            <div>
              <small>
                {c.source_type}
                {c.page_id ? ` · page ${c.page_id}` : ""}
                {c.section_heading ? ` · ${c.section_heading}` : ""}
                {" · score "}
                {c.score.toFixed(2)}
              </small>
            </div>
            <p className={c.source_type === "pdf" ? "snippet-markdown" : undefined}>{c.snippet}</p>
            {c.url && (
              <a href={c.url} target="_blank" rel="noreferrer">
                Open source
              </a>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
