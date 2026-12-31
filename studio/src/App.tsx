import React, { useCallback, useEffect, useRef, useState } from "react";
import cytoscape from "cytoscape";
import {
  graphloxApi,
  type DependencyResponse,
  type GraphResponse,
  type MetricsResponse,
  type ProductConfigData,
  type RepositorySummary,
  type SymbolDetailResponse,
  type SymbolItem,
  type TaskItem,
} from "./api";

type View = "overview" | "graph" | "symbols" | "dependencies" | "context" | "metrics" | "tasks" | "settings";

const KIND_BADGE: Record<string, string> = {
  class: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  function: "bg-violet-500/15 text-violet-300 border-violet-500/30",
  method: "bg-blue-500/15 text-blue-300 border-blue-500/30",
  file: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  module: "bg-cyan-500/15 text-cyan-300 border-cyan-500/30",
};

export default function App() {
  const [view, setView] = useState<View>("overview");
  const [repo, setRepo] = useState<RepositorySummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [indexing, setIndexing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [graph, setGraph] = useState<GraphResponse | null>(null);
  const [metrics, setMetrics] = useState<MetricsResponse | null>(null);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const cyRef = useRef<HTMLDivElement | null>(null);

  const loadRepo = useCallback(async () => {
    const r = await graphloxApi.repository();
    setRepo(r);
    return r;
  }, []);

  const refreshView = useCallback(async () => {
    try {
      setError(null);
      setLoading(true);
      await loadRepo();
      if (view === "graph") {
        setGraph(await graphloxApi.graph({ level: "module", limit: "120" }));
      } else if (view === "metrics") {
        setMetrics(await graphloxApi.metrics());
      } else if (view === "tasks") {
        setTasks((await graphloxApi.tasks()).items);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [loadRepo, view]);

  useEffect(() => {
    if (view === "symbols" || view === "settings") {
      void loadRepo().catch((e) => setError(e instanceof Error ? e.message : String(e)));
      return;
    }
    void refreshView();
  }, [view, loadRepo, refreshView]);

  useEffect(() => {
    if (view !== "graph" || !cyRef.current || !graph) return;
    const cy = cytoscape({
      container: cyRef.current,
      elements: [
        ...graph.nodes.map((n) => ({ data: { id: n.id, label: n.label, kind: n.kind } })),
        ...graph.edges.map((e, i) => ({
          data: { id: `e-${i}`, source: e.source, target: e.target, label: e.kind },
        })),
      ],
      style: [
        {
          selector: "node",
          style: {
            label: "data(label)",
            "background-color": "#5e8bff",
            color: "#e4e4e7",
            "font-size": 11,
          },
        },
        {
          selector: "edge",
          style: {
            width: 1.5,
            "line-color": "#52525b",
            "target-arrow-shape": "triangle",
            "target-arrow-color": "#52525b",
          },
        },
      ],
      layout: { name: "cose", animate: false },
    });
    return () => cy.destroy();
  }, [view, graph]);

  const handleIndex = async () => {
    try {
      setIndexing(true);
      setError(null);
      await graphloxApi.index(false);
      await refreshView();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setIndexing(false);
    }
  };

  return (
    <div className="flex h-full bg-zinc-950 text-zinc-100">
      <aside className="w-56 shrink-0 border-r border-zinc-800 bg-zinc-900/60 p-3 flex flex-col gap-1">
        <div className="px-2 py-3 flex items-center justify-between">
          <span className="font-semibold tracking-tight text-sm">GraphLox Studio</span>
          {repo && (
            <span className="text-[10px] font-mono text-zinc-500">v{repo.version}</span>
          )}
        </div>
        {(["overview", "graph", "symbols", "dependencies", "context", "metrics", "tasks", "settings"] as View[]).map((v) => (
          <button
            key={v}
            type="button"
            onClick={() => setView(v)}
            className={`text-left px-3 py-1.5 rounded text-sm capitalize transition-colors ${
              view === v ? "bg-blue-500/20 text-blue-300" : "text-zinc-400 hover:bg-zinc-800"
            }`}
          >
            {v === "graph" ? "Code Graph" : v === "context" ? "Task Context" : v === "metrics" ? "Context Metrics" : v === "tasks" ? "Task History" : v}
          </button>
        ))}
        <div className="mt-auto pt-3 border-t border-zinc-800 px-2 text-xs text-zinc-400 space-y-2">
          <div className="truncate font-medium text-zinc-200">{repo?.name ?? "Connecting…"}</div>
          <div className="text-[11px] text-zinc-500">
            {repo ? (repo.indexed ? `${repo.files_indexed} files indexed` : repo.status) : "—"}
          </div>
          <button
            type="button"
            disabled={indexing}
            onClick={() => void handleIndex()}
            className="w-full rounded bg-blue-600 hover:bg-blue-500 disabled:opacity-50 px-2.5 py-1.5 text-xs font-medium text-white"
          >
            {indexing ? "Indexing…" : repo?.indexed ? "Re-index" : "Index Repository"}
          </button>
        </div>
      </aside>

      <main className="flex-1 overflow-auto p-6">
        {error && (
          <div className="mb-4 rounded border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-300">
            {error}
          </div>
        )}

        {view === "overview" && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h1 className="text-lg font-semibold">Overview</h1>
              <button
                type="button"
                onClick={() => void refreshView()}
                className="rounded border border-zinc-700 px-2.5 py-1 text-xs text-zinc-300 hover:bg-zinc-800"
              >
                {loading ? "Refreshing…" : "Refresh"}
              </button>
            </div>
            {repo ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <Card title="Repository" value={repo.name} sub={repo.status} />
                <Card title="Files Indexed" value={String(repo.files_indexed)} sub={repo.retrieval_engine} />
                <Card title="Symbols" value={String(repo.symbols_count)} sub={`Nodes: ${repo.nodes_count}`} />
                <Card title="Relationships" value={String(repo.relationships_count)} sub="Imports, calls & inheritance" />
              </div>
            ) : (
              <div className="text-sm text-zinc-400">Loading repository summary…</div>
            )}
          </div>
        )}

        {view === "graph" && (
          <div className="space-y-3 h-full flex flex-col">
            <div className="flex items-center justify-between">
              <h1 className="text-lg font-semibold">Repository Graph (Module Aggregation)</h1>
              {graph && (
                <span className="text-xs text-zinc-400">
                  {graph.nodes.length}/{graph.total_nodes} nodes · {graph.edges.length} edges
                  {graph.truncated ? " (truncated)" : ""}
                </span>
              )}
            </div>
            {graph && graph.nodes.length === 0 ? (
              <div className="rounded border border-zinc-800 bg-zinc-900 p-8 text-center text-sm text-zinc-400">
                No graph nodes yet. Index the repository to build the dependency graph.
              </div>
            ) : (
              <div ref={cyRef} className="flex-1 min-h-[70vh] w-full rounded border border-zinc-800 bg-zinc-950" />
            )}
          </div>
        )}

        {view === "symbols" && <SymbolsView />}

        {view === "dependencies" && <DependenciesView />}

        {view === "context" && <TaskContextView defaultBudget={repo?.default_context_budget ?? 4096} />}

        {view === "tasks" && (
          <div className="space-y-3">
            <h1 className="text-lg font-semibold">Task History ({tasks.length})</h1>
            {loading ? (
              <div className="text-sm text-zinc-400">Loading task history…</div>
            ) : tasks.length === 0 ? (
              <div className="rounded border border-zinc-800 bg-zinc-900 p-8 text-center text-sm text-zinc-400">
                No retrieval tasks recorded yet.
              </div>
            ) : (
              <div className="overflow-auto rounded border border-zinc-800 bg-zinc-900">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-zinc-800 text-zinc-400 uppercase">
                    <tr>
                      <th className="px-3 py-2">Task</th>
                      <th className="px-3 py-2">Source</th>
                      <th className="px-3 py-2">Engine</th>
                      <th className="px-3 py-2">Status</th>
                      <th className="px-3 py-2">Tokens</th>
                      <th className="px-3 py-2">Latency</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-800">
                    {tasks.map((t) => (
                      <tr key={t.task_id} className="hover:bg-zinc-800/50">
                        <td className="px-3 py-2 font-medium text-zinc-200">{t.title}</td>
                        <td className="px-3 py-2 text-zinc-400">{t.source}</td>
                        <td className="px-3 py-2 font-mono text-zinc-300">{t.engine ?? "—"}</td>
                        <td className="px-3 py-2">{t.status ?? "—"}</td>
                        <td className="px-3 py-2 font-mono">
                          {t.tokens_used ?? "—"} / {t.token_budget ?? "—"}
                        </td>
                        <td className="px-3 py-2 font-mono">
                          {t.duration_ms != null ? `${t.duration_ms} ms` : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {view === "metrics" && (
          <div className="space-y-4">
            <h1 className="text-lg font-semibold">Metrics</h1>
            {loading || !metrics ? (
              <div className="text-sm text-zinc-400">Loading metrics…</div>
            ) : (
              <>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  <Card title="Retrievals" value={String(metrics.retrieval.retrieval_count)} sub={`${metrics.retrieval.successful_count} ok · ${metrics.retrieval.error_count} error`} />
                  <Card title="Avg Latency" value={metrics.retrieval.avg_latency_ms != null ? `${metrics.retrieval.avg_latency_ms} ms` : "—"} sub={`Index runs: ${metrics.indexing.total_runs}`} />
                  <Card title="Avg Tokens" value={metrics.retrieval.avg_tokens_used != null ? String(metrics.retrieval.avg_tokens_used) : "—"} sub={`Total: ${metrics.retrieval.total_tokens_used}`} />
                  <Card title="Avg Budget Util." value={metrics.retrieval.avg_budget_utilization != null ? `${Math.round(metrics.retrieval.avg_budget_utilization * 100)}%` : "—"} sub="Real telemetry only" />
                </div>
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                  <div className="rounded-lg border border-dashed border-zinc-700 bg-zinc-900/70 p-4 text-sm text-zinc-300">
                    <div className="font-semibold mb-1">Ground-Truth Quality — Not measured</div>
                    <p className="text-xs text-zinc-400">{metrics.ground_truth_quality.note}</p>
                  </div>
                  <div className="rounded-lg border border-dashed border-zinc-700 bg-zinc-900/70 p-4 text-sm text-zinc-300">
                    <div className="font-semibold mb-1">
                      Task Outcomes — {metrics.task_outcomes.measured ? `${metrics.task_outcomes.verification_count} recorded` : "Not measured"}
                    </div>
                    <p className="text-xs text-zinc-400">
                      {metrics.task_outcomes.note ?? "External verification runs recorded."}
                    </p>
                  </div>
                </div>
              </>
            )}
          </div>
        )}

        {view === "settings" && <SettingsView onSaved={() => void loadRepo()} />}
      </main>
    </div>
  );
}

function SymbolsView() {
  const [query, setQuery] = useState("");
  const [entityType, setEntityType] = useState("");
  const [offset, setOffset] = useState(0);
  const limit = 40;

  const [items, setItems] = useState<SymbolItem[]>([]);
  const [total, setTotal] = useState(0);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<SymbolDetailResponse | null>(null);
  const [deps, setDeps] = useState<DependencyResponse | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const loadSymbols = useCallback(async (q: string, kind: string, off: number) => {
    try {
      setLoading(true);
      setError(null);
      const params: Record<string, string> = { limit: String(limit), offset: String(off) };
      if (q.trim()) params.q = q.trim();
      if (kind) params.entity_type = kind;
      const res = await graphloxApi.symbols(params);
      setItems(res.items);
      setTotal(res.total);
      setWarnings(res.warnings ?? []);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSymbols(query, entityType, offset);
  }, [offset, entityType, loadSymbols]);

  const inspectSymbol = useCallback(async (nodeId: string) => {
    try {
      setSelectedId(nodeId);
      setDetailLoading(true);
      setError(null);
      const [det, dep] = await Promise.all([
        graphloxApi.symbolDetail(nodeId),
        graphloxApi.dependencies(nodeId, 2),
      ]);
      setDetail(det);
      setDeps(dep);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setDetail(null);
      setDeps(null);
    } finally {
      setDetailLoading(false);
    }
  }, []);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setOffset(0);
    void loadSymbols(query, entityType, 0);
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <h1 className="text-lg font-semibold">Symbols ({total})</h1>
        <form onSubmit={handleSearch} className="flex items-center gap-2 flex-wrap">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search symbol name or path…"
            className="rounded border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs text-zinc-100 placeholder-zinc-500 focus:border-blue-500 focus:outline-none w-60"
          />
          <select
            value={entityType}
            onChange={(e) => {
              setEntityType(e.target.value);
              setOffset(0);
            }}
            className="rounded border border-zinc-700 bg-zinc-900 px-2.5 py-1.5 text-xs text-zinc-100"
          >
            <option value="">All types</option>
            <option value="class">class</option>
            <option value="function">function</option>
            <option value="method">method</option>
            <option value="file">file</option>
          </select>
          <button
            type="submit"
            className="rounded bg-blue-600 hover:bg-blue-500 px-3 py-1.5 text-xs font-medium text-white"
          >
            Search
          </button>
        </form>
      </div>

      {error && (
        <div className="rounded border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-300">
          {error}
        </div>
      )}
      {warnings.length > 0 && (
        <div className="rounded border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-200">
          {warnings.join(" · ")}
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-5 gap-4">
        <div className="xl:col-span-3 rounded border border-zinc-800 bg-zinc-900 overflow-hidden flex flex-col">
          {loading ? (
            <div className="p-8 text-center text-sm text-zinc-400">Loading symbols…</div>
          ) : items.length === 0 ? (
            <div className="p-8 text-center text-sm text-zinc-400">
              No symbols match your filter. Index the repository or adjust your search.
            </div>
          ) : (
            <div className="overflow-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-zinc-800 text-zinc-400 uppercase">
                  <tr>
                    <th className="px-3 py-2">Symbol</th>
                    <th className="px-3 py-2">Type</th>
                    <th className="px-3 py-2">File & Lines</th>
                    <th className="px-3 py-2 text-right">In / Out</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-800">
                  {items.map((sym) => (
                    <tr
                      key={sym.node_id}
                      onClick={() => void inspectSymbol(sym.node_id)}
                      className={`cursor-pointer hover:bg-zinc-800/60 ${
                        selectedId === sym.node_id ? "bg-blue-500/10" : ""
                      }`}
                    >
                      <td className="px-3 py-2 font-mono">
                        <div className="text-zinc-100 font-medium">{sym.name}</div>
                        <div className="text-[11px] text-zinc-500 truncate max-w-xs">{sym.qualified_name}</div>
                      </td>
                      <td className="px-3 py-2">
                        <span className={`inline-block rounded border px-1.5 py-0.5 text-[11px] ${KIND_BADGE[sym.kind] ?? "bg-zinc-800 text-zinc-300 border-zinc-700"}`}>
                          {sym.kind}
                        </span>
                      </td>
                      <td className="px-3 py-2 font-mono text-zinc-300">
                        {sym.file_path ?? "—"}
                        {sym.start_line != null && (
                          <span className="text-zinc-500">:{sym.start_line}{sym.end_line != null ? `–${sym.end_line}` : ""}</span>
                        )}
                      </td>
                      <td className="px-3 py-2 text-right font-mono text-zinc-400">
                        {sym.incoming_count ?? 0} / {sym.outgoing_count ?? 0}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <div className="mt-auto border-t border-zinc-800 px-3 py-2 flex items-center justify-between text-xs text-zinc-400">
            <span>
              {items.length ? `${offset + 1}–${offset + items.length}` : "0"} of {total}
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={offset <= 0}
                onClick={() => setOffset((p) => Math.max(0, p - limit))}
                className="rounded border border-zinc-700 px-2.5 py-1 disabled:opacity-40 hover:bg-zinc-800"
              >
                Prev
              </button>
              <button
                type="button"
                disabled={offset + limit >= total}
                onClick={() => setOffset((p) => p + limit)}
                className="rounded border border-zinc-700 px-2.5 py-1 disabled:opacity-40 hover:bg-zinc-800"
              >
                Next
              </button>
            </div>
          </div>
        </div>

        <div className="xl:col-span-2 rounded border border-zinc-800 bg-zinc-900 p-4 space-y-3">
          <div className="text-xs font-semibold uppercase tracking-wide text-zinc-400">Symbol Inspector</div>
          {detailLoading ? (
            <div className="text-sm text-zinc-400">Loading symbol details…</div>
          ) : !detail ? (
            <div className="text-sm text-zinc-500">Select a symbol to inspect metadata, redacted source, and dependencies.</div>
          ) : (
            <div className="space-y-3 text-xs">
              <div>
                <div className="flex items-center gap-2 mb-1">
                  <span className={`inline-block rounded border px-1.5 py-0.5 text-[11px] ${KIND_BADGE[detail.node.kind] ?? "bg-zinc-800 text-zinc-300 border-zinc-700"}`}>
                    {detail.node.kind}
                  </span>
                  <span className="text-zinc-500 font-mono">{detail.node.language}</span>
                </div>
                <div className="text-sm font-semibold font-mono break-all text-zinc-100">{detail.node.qualified_name}</div>
                <div className="text-zinc-400 font-mono mt-0.5">
                  {detail.node.file_path ?? "—"}:{detail.node.start_line ?? ""}–{detail.node.end_line ?? ""}
                </div>
              </div>

              {detail.source && (
                <div>
                  <div className="text-[11px] uppercase text-zinc-500 mb-1">
                    Source {detail.source.truncated ? "(truncated)" : ""}
                  </div>
                  <pre className="rounded border border-zinc-800 bg-zinc-950 p-3 font-mono text-[11px] overflow-auto max-h-64 whitespace-pre">
                    {detail.source.content}
                  </pre>
                </div>
              )}

              <div>
                <div className="text-[11px] uppercase text-zinc-500 mb-1">
                  Direct Dependencies ({deps?.direct_dependencies.length ?? detail.outgoing.length})
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {(deps?.direct_dependencies ?? detail.outgoing).slice(0, 16).map((d, i) => {
                    const targetId = d.node_id ?? d.target_id;
                    return (
                      <button
                        key={`${targetId ?? d.qualified_name}-${i}`}
                        type="button"
                        disabled={!targetId}
                        onClick={() => targetId && void inspectSymbol(targetId)}
                        className="rounded border border-zinc-700 bg-zinc-800/70 hover:bg-zinc-700 px-2 py-0.5 font-mono text-[11px] text-zinc-200 disabled:opacity-60"
                      >
                        {d.relationship}: {d.qualified_name.split(".").pop()}
                      </button>
                    );
                  })}
                  {(deps?.direct_dependencies ?? detail.outgoing).length === 0 && (
                    <span className="text-zinc-500">None</span>
                  )}
                </div>
              </div>

              <div>
                <div className="text-[11px] uppercase text-zinc-500 mb-1">
                  Reverse Dependencies ({deps?.reverse_dependencies.length ?? detail.incoming.length})
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {(deps?.reverse_dependencies ?? detail.incoming).slice(0, 16).map((d, i) => {
                    const srcId = d.node_id ?? d.source_id;
                    return (
                      <button
                        key={`${srcId ?? d.qualified_name}-${i}`}
                        type="button"
                        disabled={!srcId}
                        onClick={() => srcId && void inspectSymbol(srcId)}
                        className="rounded border border-zinc-700 bg-zinc-800/70 hover:bg-zinc-700 px-2 py-0.5 font-mono text-[11px] text-zinc-200 disabled:opacity-60"
                      >
                        {d.relationship}: {d.qualified_name.split(".").pop()}
                      </button>
                    );
                  })}
                  {(deps?.reverse_dependencies ?? detail.incoming).length === 0 && (
                    <span className="text-zinc-500">None</span>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function SettingsView({ onSaved }: { onSaved: () => void }) {
  const [config, setConfig] = useState<ProductConfigData | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    graphloxApi
      .config()
      .then((data) => {
        if (active) setConfig(data);
      })
      .catch((e) => {
        if (active) setError(e instanceof Error ? e.message : String(e));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!config) return;
    setSuccess(null);
    if (
      !Number.isInteger(config.default_context_budget) ||
      config.default_context_budget < 100 ||
      config.default_context_budget > config.max_context_budget
    ) {
      setError(`Default budget must be an integer between 100 and ${config.max_context_budget}.`);
      return;
    }
    if (!Number.isInteger(config.telemetry_retention_days) || config.telemetry_retention_days < 1) {
      setError("Retention days must be an integer >= 1.");
      return;
    }
    if (!Number.isInteger(config.telemetry_max_events) || config.telemetry_max_events < 10) {
      setError("Max stored events must be an integer >= 10.");
      return;
    }
    try {
      setSaving(true);
      setError(null);
      const updated = await graphloxApi.updateConfig({
        retrieval_engine: config.retrieval_engine,
        default_context_budget: config.default_context_budget,
        telemetry_enabled: config.telemetry_enabled,
        telemetry_privacy_mode: config.telemetry_privacy_mode,
        telemetry_store_context_snapshot: config.telemetry_store_context_snapshot,
        telemetry_retention_days: config.telemetry_retention_days,
        telemetry_max_events: config.telemetry_max_events,
        logging_level: config.logging_level,
      });
      setConfig(updated);
      setSuccess("Settings saved to .graphlox/config.json.");
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div className="text-sm text-zinc-400">Loading settings…</div>;
  if (!config) {
    return (
      <div className="rounded border border-red-500/40 bg-red-500/10 p-4 text-sm text-red-300">
        {error ?? "Failed to load configuration."}
      </div>
    );
  }

  return (
    <form onSubmit={(e) => void handleSave(e)} className="max-w-xl rounded-lg border border-zinc-800 bg-zinc-900 p-5 space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-lg font-semibold">Settings</h1>
        <span className="text-[11px] font-mono text-zinc-500">
          API: {config.api_host}:{config.api_port} (localhost only)
        </span>
      </div>

      {error && (
        <div className="rounded border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-300">{error}</div>
      )}
      {success && (
        <div className="rounded border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs text-emerald-300">{success}</div>
      )}

      <div className="space-y-1">
        <label className="text-xs text-zinc-400 block">Retrieval Engine</label>
        <select
          value={config.retrieval_engine}
          onChange={(e) => setConfig({ ...config, retrieval_engine: e.target.value as ProductConfigData["retrieval_engine"] })}
          className="w-full rounded border border-zinc-700 bg-zinc-950 px-3 py-1.5 text-sm"
        >
          <option value="repo_intel">repo_intel (default)</option>
          <option value="hybrid_v27">hybrid_v27</option>
          <option value="adco_v1_1">adco_v1_1 (frozen ADCO)</option>
          <option value="adco_v1_2_1">adco_v1_2_1 (frozen ADCO)</option>
        </select>
      </div>

      <div className="space-y-1">
        <label className="text-xs text-zinc-400 block">Default Context Budget (tokens)</label>
        <input
          type="number"
          min={100}
          max={config.max_context_budget}
          value={config.default_context_budget}
          onChange={(e) => setConfig({ ...config, default_context_budget: Number(e.target.value) })}
          className="w-full rounded border border-zinc-700 bg-zinc-950 px-3 py-1.5 text-sm"
        />
      </div>

      <div className="space-y-1">
        <label className="text-xs text-zinc-400 block">Telemetry Privacy Mode</label>
        <select
          value={config.telemetry_privacy_mode}
          onChange={(e) => setConfig({ ...config, telemetry_privacy_mode: e.target.value as ProductConfigData["telemetry_privacy_mode"] })}
          className="w-full rounded border border-zinc-700 bg-zinc-950 px-3 py-1.5 text-sm"
        >
          <option value="redacted">redacted (default — scrubs secrets)</option>
          <option value="summary_only">summary_only (first line only, no context snapshot)</option>
          <option value="full">full (longer text, still scrubs secrets)</option>
        </select>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1">
          <label className="text-xs text-zinc-400 block">Retention (days)</label>
          <input
            type="number"
            min={1}
            value={config.telemetry_retention_days}
            onChange={(e) => setConfig({ ...config, telemetry_retention_days: Number(e.target.value) })}
            className="w-full rounded border border-zinc-700 bg-zinc-950 px-3 py-1.5 text-sm"
          />
        </div>
        <div className="space-y-1">
          <label className="text-xs text-zinc-400 block">Max Stored Events</label>
          <input
            type="number"
            min={10}
            value={config.telemetry_max_events}
            onChange={(e) => setConfig({ ...config, telemetry_max_events: Number(e.target.value) })}
            className="w-full rounded border border-zinc-700 bg-zinc-950 px-3 py-1.5 text-sm"
          />
        </div>
      </div>

      <div className="space-y-2 text-xs text-zinc-300">
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={config.telemetry_enabled}
            onChange={(e) => setConfig({ ...config, telemetry_enabled: e.target.checked })}
          />
          Enable local SQLite task telemetry
        </label>
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={config.telemetry_store_context_snapshot}
            onChange={(e) => setConfig({ ...config, telemetry_store_context_snapshot: e.target.checked })}
          />
          Store redacted context snapshots (ignored in summary_only mode)
        </label>
      </div>

      <div className="space-y-1">
        <label className="text-xs text-zinc-400 block">Log Level</label>
        <select
          value={config.logging_level}
          onChange={(e) => setConfig({ ...config, logging_level: e.target.value as ProductConfigData["logging_level"] })}
          className="w-full rounded border border-zinc-700 bg-zinc-950 px-3 py-1.5 text-sm"
        >
          <option value="DEBUG">DEBUG</option>
          <option value="INFO">INFO</option>
          <option value="WARNING">WARNING</option>
          <option value="ERROR">ERROR</option>
        </select>
      </div>

      <button
        type="submit"
        disabled={saving}
        className="rounded bg-blue-600 hover:bg-blue-500 disabled:opacity-50 px-4 py-1.5 text-sm font-medium text-white"
      >
        {saving ? "Saving…" : "Save Settings"}
      </button>
    </form>
  );
}

function DependenciesView() {
  const [target, setTarget] = useState("");
  const [dep, setDep] = useState<DependencyResponse | null>(null);
  const [related, setRelated] = useState<Array<{ file_path: string; edge_count: number; relationships: string[] }>>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const inspect = async (q: string) => {
    const clean = q.trim();
    if (!clean) return;
    try {
      setLoading(true);
      setError(null);
      const [d, r] = await Promise.all([
        graphloxApi.dependencies(clean, 2),
        graphloxApi.relatedFiles(clean).catch(() => ({ found: false, related_files: [] })),
      ]);
      setDep(d);
      setRelated(r.related_files ?? []);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setDep(null);
      setRelated([]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold">Dependency Explorer</h1>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void inspect(target);
        }}
        className="flex gap-2"
      >
        <input
          value={target}
          onChange={(e) => setTarget(e.target.value)}
          placeholder="Symbol name, qualified name, node ID, or file path…"
          className="flex-1 rounded border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-sm"
        />
        <button type="submit" className="rounded bg-blue-600 hover:bg-blue-500 px-3 py-1.5 text-xs font-medium text-white">
          {loading ? "Loading…" : "Inspect"}
        </button>
      </form>
      {error && <div className="rounded border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-300">{error}</div>}
      {dep && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
          <div className="rounded border border-zinc-800 bg-zinc-900 p-4 space-y-2">
            <div className="font-semibold text-zinc-300">Direct Outgoing ({dep.direct_dependencies.length})</div>
            {dep.direct_dependencies.slice(0, 30).map((x, i) => (
              <div key={i} className="font-mono text-zinc-400">
                [{x.relationship}] {x.qualified_name}
              </div>
            ))}
          </div>
          <div className="rounded border border-zinc-800 bg-zinc-900 p-4 space-y-2">
            <div className="font-semibold text-zinc-300">Incoming / Reverse ({dep.reverse_dependencies.length})</div>
            {dep.reverse_dependencies.slice(0, 30).map((x, i) => (
              <div key={i} className="font-mono text-zinc-400">
                [{x.relationship}] {x.qualified_name}
              </div>
            ))}
          </div>
          <div className="lg:col-span-2 rounded border border-zinc-800 bg-zinc-900 p-4 space-y-2">
            <div className="font-semibold text-zinc-300">Related Files ({related.length})</div>
            {related.map((f) => (
              <div key={f.file_path} className="font-mono text-zinc-400">
                {f.file_path} ({f.edge_count} edges: {f.relationships.join(", ")})
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function TaskContextView({ defaultBudget }: { defaultBudget: number }) {
  const [prompt, setPrompt] = useState("");
  const [budget, setBudget] = useState(defaultBudget);
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const run = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prompt.trim()) return;
    try {
      setLoading(true);
      setError(null);
      setCopied(false);
      setResult(await graphloxApi.retrieve(prompt.trim(), budget));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  const ctxText = typeof result?.context === "string" ? result.context : "";

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold">Task Context</h1>
      <form onSubmit={(e) => void run(e)} className="rounded border border-zinc-800 bg-zinc-900 p-4 space-y-3">
        <textarea
          rows={3}
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="Add authentication to the payment API."
          className="w-full rounded border border-zinc-700 bg-zinc-950 p-2.5 text-sm"
        />
        <div className="flex items-center gap-3">
          <input
            type="number"
            min={100}
            max={32768}
            value={budget}
            onChange={(e) => setBudget(Number(e.target.value))}
            className="w-32 rounded border border-zinc-700 bg-zinc-950 px-2.5 py-1.5 text-xs"
          />
          <button type="submit" disabled={loading} className="rounded bg-blue-600 hover:bg-blue-500 disabled:opacity-50 px-3 py-1.5 text-xs font-medium text-white">
            {loading ? "Retrieving…" : "Retrieve Context"}
          </button>
        </div>
      </form>
      {error && <div className="rounded border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-300">{error}</div>}
      {result && (
        <div className="rounded border border-zinc-800 bg-zinc-900 p-4 space-y-3 text-xs">
          <div className="flex items-center justify-between">
            <span>
              Status: <strong>{String(result.status)}</strong> · Tokens: {String(result.tokens_used)} / {String(result.token_budget)}
            </span>
            {ctxText && (
              <button
                type="button"
                onClick={() => {
                  void navigator.clipboard.writeText(ctxText);
                  setCopied(true);
                }}
                className="rounded border border-zinc-700 px-2.5 py-1 hover:bg-zinc-800"
              >
                {copied ? "Copied!" : "Copy Context"}
              </button>
            )}
          </div>
          <pre className="rounded border border-zinc-800 bg-zinc-950 p-3 font-mono text-[11px] overflow-auto max-h-96 whitespace-pre">
            {ctxText || "No context returned."}
          </pre>
        </div>
      )}
    </div>
  );
}

function Card({ title, value, sub }: { title: string; value: string; sub: string }) {
  return (
    <div className="rounded-lg border border-zinc-800 bg-zinc-900 p-4">
      <div className="text-xs uppercase tracking-wide text-zinc-500">{title}</div>
      <div className="mt-1 text-2xl font-semibold break-words">{value}</div>
      <div className="mt-1 text-xs text-zinc-400">{sub}</div>
    </div>
  );
}
