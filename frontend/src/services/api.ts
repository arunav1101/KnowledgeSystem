const API_BASE = import.meta.env.VITE_API_BASE || "/api/v1";

export interface SourceCitation {
  chunk_id: string;
  source_type: string;
  source_name: string;
  title?: string;
  section_heading?: string;
  page_id?: string;
  issue_key?: string;
  test_case_id?: string;
  url?: string;
  snippet: string;
  score: number;
}

export interface SearchResponse {
  answer: string;
  citations: SourceCitation[];
  query_id: string;
}

export interface TraceabilityResponse {
  requirement?: { key: string; title: string; url?: string; source_type: string; relationship: string };
  stories: Array<{ key: string; title: string; url?: string; source_type: string; relationship: string }>;
  test_cases: Array<{ key: string; title: string; url?: string; source_type: string; relationship: string }>;
  gaps: string[];
  query_id: string;
}

export interface GapAnalysisResponse {
  release?: string;
  total_stories: number;
  covered: number;
  partial: number;
  missing: number;
  items: Array<{
    story_key: string;
    story_title: string;
    test_coverage: "covered" | "partial" | "missing";
    linked_tests: string[];
    recommendation: string;
  }>;
  query_id: string;
}

export interface GenerateTestsResponse {
  test_cases: Array<{
    title: string;
    steps: string[];
    expected_result: string;
    priority: string;
    linked_story?: string;
  }>;
  source_citations: SourceCitation[];
  query_id: string;
}

export interface ReleaseReadinessResponse {
  release: string;
  readiness_score: number;
  summary: string;
  open_bugs: number;
  critical_bugs: number;
  stories_without_tests: number;
  test_pass_rate?: number;
  blockers: string[];
  recommendations: string[];
  query_id: string;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    "X-Permission-Group": "qa-team",
    ...(options.headers as Record<string, string>),
  };
  if (!(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Request failed: ${res.status}`);
  }
  return res.json();
}

export const api = {
  search: (query: string, filters?: Record<string, string>) =>
    request<SearchResponse>("/search", {
      method: "POST",
      body: JSON.stringify({ query, filters, top_k: 10 }),
    }),

  traceability: (payload: { query?: string; requirement_id?: string; story_key?: string }) =>
    request<TraceabilityResponse>("/qa/traceability", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  gapAnalysis: (payload: { release?: string; project?: string; sprint?: string }) =>
    request<GapAnalysisResponse>("/qa/gap-analysis", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  generateTests: (payload: { requirement_text?: string; story_key?: string; count?: number }) =>
    request<GenerateTestsResponse>("/qa/generate-tests", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  releaseReadiness: (payload: { release: string; project?: string }) =>
    request<ReleaseReadinessResponse>("/qa/release-readiness", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  ingestFiles: (files: FileList) => {
    const form = new FormData();
    Array.from(files).forEach((f) => form.append("files", f));
    return request<{ status: string; chunks_indexed: number }>("/ingest/files", {
      method: "POST",
      body: form,
      headers: {},
    });
  },
};
