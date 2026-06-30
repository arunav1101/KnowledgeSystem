import { useState } from "react";
import SearchBox from "./components/SearchBox";
import SourceCitations from "./components/SourceCitations";
import TraceabilityView from "./components/TraceabilityView";
import GapAnalysisView from "./components/GapAnalysisView";
import ReleaseReadinessView from "./components/ReleaseReadinessView";
import TestCaseGenerator from "./components/TestCaseGenerator";
import { api, SearchResponse } from "./services/api";

type Tab = "search" | "traceability" | "gaps" | "release" | "tests" | "ingest";

export default function App() {
  const [tab, setTab] = useState<Tab>("search");
  const [searchResult, setSearchResult] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ingestStatus, setIngestStatus] = useState<string | null>(null);

  const handleSearch = async (query: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.search(query);
      setSearchResult(data);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  const handleIngest = async (files: FileList | null) => {
    if (!files?.length) return;
    setIngestStatus("Uploading...");
    try {
      const res = await api.ingestFiles(files);
      setIngestStatus(`Indexed ${res.chunks_indexed} chunks (${res.status})`);
    } catch (e) {
      setIngestStatus((e as Error).message);
    }
  };

  const tabs: { id: Tab; label: string }[] = [
    { id: "search", label: "Search" },
    { id: "traceability", label: "Traceability" },
    { id: "gaps", label: "Gap Analysis" },
    { id: "release", label: "Release Readiness" },
    { id: "tests", label: "Test Generator" },
    { id: "ingest", label: "Ingest Files" },
  ];

  return (
    <div className="app">
      <header>
        <h1>Knowledge & Traceability Platform</h1>
        <p>RAG-powered search across requirements, Confluence, Jira stories, bugs, and test cases.</p>
      </header>

      <nav className="tabs">
        {tabs.map((t) => (
          <button key={t.id} className={tab === t.id ? "active" : ""} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </nav>

      {tab === "search" && (
        <>
          <SearchBox onSearch={handleSearch} loading={loading} />
          {error && <div className="error">{error}</div>}
          {searchResult && (
            <>
              <div className="panel">
                <h2>Answer</h2>
                <div className="answer">{searchResult.answer}</div>
                <small>Query ID: {searchResult.query_id}</small>
              </div>
              <SourceCitations citations={searchResult.citations} />
            </>
          )}
        </>
      )}

      {tab === "traceability" && <TraceabilityView />}
      {tab === "gaps" && <GapAnalysisView />}
      {tab === "release" && <ReleaseReadinessView />}
      {tab === "tests" && <TestCaseGenerator />}

      {tab === "ingest" && (
        <div className="panel">
          <h2>Ingest PDF / Word Documents</h2>
          <input type="file" multiple accept=".pdf,.docx,.doc" onChange={(e) => handleIngest(e.target.files)} />
          {ingestStatus && <p>{ingestStatus}</p>}
        </div>
      )}
    </div>
  );
}
