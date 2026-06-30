import { useState } from "react";

interface SearchBoxProps {
  onSearch: (query: string) => void;
  loading?: boolean;
}

export default function SearchBox({ onSearch, loading }: SearchBoxProps) {
  const [query, setQuery] = useState("");

  return (
    <div className="panel">
      <h2>Ask a Question</h2>
      <textarea
        rows={3}
        placeholder="e.g. What test cases cover PROJ-123? Show release 2.1 requirements."
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      <button className="primary" disabled={loading || !query.trim()} onClick={() => onSearch(query)}>
        {loading ? "Searching..." : "Search"}
      </button>
    </div>
  );
}
