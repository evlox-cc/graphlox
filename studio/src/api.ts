export interface RepositorySummary {
  repo_id: string;
  name: string;
  root_path: string;
  version: string;
  indexed: boolean;
  status: string;
  files_indexed: number;
  symbols_count: number;
  relationships_count: number;
  nodes_count: number;
  languages: Record<string, number>;
  major_modules: Array<{ module: string; files: number; symbols: number }>;
  last_indexed_at_utc: string | null;
  last_index_mode: string | null;
  last_index_duration_ms?: number | null;
  nodes_by_kind?: Record<string, number>;
  edges_by_kind?: Record<string, number>;
  retrieval_engine: string;
  default_context_budget: number;
}

export interface GraphNodeItem {
  id: string;
  label: string;
  qualified_name?: string;
  kind: string;
  language?: string;
  file_path?: string;
  start_line?: number | null;
  end_line?: number | null;
  files_count?: number;
  symbols_count?: number;
}

export interface GraphEdgeItem {
  source: string;
  target: string;
  kind: string;
  weight?: number;
}

export interface GraphResponse {
  level: string;
  nodes: GraphNodeItem[];
  edges: GraphEdgeItem[];
  total_nodes: number;
  total_edges: number;
  truncated: boolean;
  warnings: string[];
}

export interface SymbolItem {
  node_id: string;
  name: string;
  qualified_name: string;
  kind: string;
  language?: string;
  file_path: string | null;
  start_line: number | null;
  end_line: number | null;
  signature?: string | null;
  incoming_count?: number;
  outgoing_count?: number;
}

export interface SymbolsListResponse {
  items: SymbolItem[];
  total: number;
  limit: number;
  offset: number;
  warnings: string[];
}

export interface SymbolEdgeRef {
  source_id?: string;
  target_id?: string;
  node_id?: string;
  qualified_name: string;
  kind: string;
  file_path: string | null;
  relationship: string;
  evidence_type?: string;
  confidence?: number;
  line_no?: number | null;
}

export interface SymbolDetailResponse {
  found: boolean;
  node: {
    node_id: string;
    name: string;
    qualified_name: string;
    kind: string;
    language: string;
    file_path: string | null;
    start_line: number | null;
    end_line: number | null;
    signature?: string | null;
  };
  source: {
    start_line: number;
    end_line: number;
    truncated: boolean;
    content: string;
  } | null;
  incoming: SymbolEdgeRef[];
  outgoing: SymbolEdgeRef[];
  related_symbols: string[];
}

export interface DependencyResponse {
  found: boolean;
  direct_dependencies: SymbolEdgeRef[];
  reverse_dependencies: SymbolEdgeRef[];
  transitive_affected: Array<Record<string, unknown>>;
}

export interface TaskItem {
  task_id: string;
  title: string;
  description_safe: string;
  source: string;
  engine: string | null;
  status: string | null;
  token_budget: number | null;
  tokens_used: number | null;
  selected_files_count: number | null;
  duration_ms: number | null;
  created_at_utc: string;
}

export interface MetricsResponse {
  indexing: {
    total_runs: number;
    avg_duration_ms: number | null;
  };
  retrieval: {
    retrieval_count: number;
    successful_count: number;
    empty_count: number;
    error_count: number;
    avg_latency_ms: number | null;
    avg_tokens_used: number | null;
    total_tokens_used: number;
    avg_budget_utilization: number | null;
  };
  ground_truth_quality: {
    measured: boolean;
    note: string;
  };
  task_outcomes: {
    measured: boolean;
    verification_count: number;
    note: string | null;
  };
}

export interface ProductConfigData {
  retrieval_engine: "repo_intel" | "hybrid_v27" | "adco_v1_1" | "adco_v1_2_1";
  default_context_budget: number;
  max_context_budget: number;
  telemetry_enabled: boolean;
  telemetry_privacy_mode: "redacted" | "summary_only" | "full";
  telemetry_store_context_snapshot: boolean;
  telemetry_retention_days: number;
  telemetry_max_events: number;
  logging_level: "DEBUG" | "INFO" | "WARNING" | "ERROR";
  api_host: string;
  api_port: number;
}

const API_BASE = (import.meta.env.VITE_GRAPHLOX_API_BASE ?? "").replace(/\/$/, "");

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  const data = (await res.json().catch(() => ({ error: `HTTP ${res.status}` }))) as Record<string, unknown>;
  if (!res.ok) {
    throw new Error(typeof data.error === "string" ? data.error : `HTTP ${res.status}`);
  }
  return data as T;
}

export const graphloxApi = {
  health: () => req<{ status: string; version: string }>("/api/health"),
  repository: () => req<RepositorySummary>("/api/repository"),
  stats: () => req<Record<string, unknown>>("/api/repository/stats"),
  index: (forceFull = false) =>
    req<Record<string, unknown>>("/api/index", {
      method: "POST",
      body: JSON.stringify({ force_full: forceFull }),
    }),
  graph: (params: Record<string, string>) =>
    req<GraphResponse>(`/api/graph?${new URLSearchParams(params).toString()}`),
  symbols: (params: Record<string, string>) =>
    req<SymbolsListResponse>(`/api/symbols?${new URLSearchParams(params).toString()}`),
  symbolDetail: (id: string) => req<SymbolDetailResponse>(`/api/symbols/${encodeURIComponent(id)}`),
  dependencies: (id: string, maxDepth = 2) =>
    req<DependencyResponse>(`/api/dependencies/${encodeURIComponent(id)}?max_depth=${maxDepth}`),
  relatedFiles: (id: string, limit = 25) =>
    req<{ found: boolean; related_files: Array<{ file_path: string; edge_count: number; relationships: string[] }> }>(
      `/api/related-files/${encodeURIComponent(id)}?limit=${limit}`,
    ),
  doctor: () =>
    req<{ healthy: boolean; version: string; repository_root: string; checks: Array<{ name: string; status: string; detail: string }> }>(
      "/api/doctor",
    ),
  tasks: () => req<{ items: TaskItem[]; total: number }>("/api/tasks"),
  taskDetail: (id: string) => req<Record<string, unknown>>(`/api/tasks/${encodeURIComponent(id)}`),
  taskContext: (id: string) => req<Record<string, unknown>>(`/api/tasks/${encodeURIComponent(id)}/context`),
  retrieve: (taskDescription: string, tokenBudget?: number) =>
    req<Record<string, unknown>>("/api/tasks/retrieve", {
      method: "POST",
      body: JSON.stringify({ task_description: taskDescription, token_budget: tokenBudget }),
    }),
  metrics: () => req<MetricsResponse>("/api/metrics"),
  costOptimization: () => req<Record<string, unknown>>("/api/cost-optimization"),
  strategy: (task: string, tokenBudget?: number) =>
    req<Record<string, unknown>>(
      `/api/cost-optimization/strategy?${new URLSearchParams({
        task,
        ...(tokenBudget != null ? { token_budget: String(tokenBudget) } : {}),
      }).toString()}`,
    ),
  config: () => req<ProductConfigData>("/api/config"),
  updateConfig: (patch: Partial<ProductConfigData>) =>
    req<ProductConfigData>("/api/config", {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
};
