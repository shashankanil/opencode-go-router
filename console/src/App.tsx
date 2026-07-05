import { useCallback, useEffect, useMemo, useState } from "react";
import {
  applyConfig,
  classify,
  fetchConfig,
  fetchLogs,
  fetchMeta,
  getApiKey,
  setApiKey,
  type RouterConfig,
} from "./api";

type Tab = "play" | "routes" | "bias" | "thresholds" | "logs";

type RouteRow = {
  default: string;
  fallback?: string | null;
  protected: boolean;
};

type Bias = {
  visual_quality: number;
  debug_depth: number;
  cost_saving: number;
  safety_strictness: number;
};

type Complexity = {
  token_tiny_max: number;
  token_medium_min: number;
  token_hard_min: number;
  token_repo_wide_min: number;
  files_hard_min: number;
  files_repo_wide_min: number;
  failure_recovery_min_count: number;
};

const TABS: { id: Tab; label: string }[] = [
  { id: "play", label: "Playground" },
  { id: "routes", label: "Routes" },
  { id: "bias", label: "Bias mixer" },
  { id: "thresholds", label: "Thresholds" },
  { id: "logs", label: "Logs" },
];

function downloadYaml(config: RouterConfig) {
  const blob = new Blob([JSON.stringify(config, null, 2)], {
    type: "application/json",
  });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "router-config.json";
  a.click();
}

export default function App() {
  const [tab, setTab] = useState<Tab>("play");
  const [apiKey, setApiKeyState] = useState(getApiKey);
  const [quotaMode, setQuotaMode] = useState("normal");
  const [config, setConfig] = useState<RouterConfig | null>(null);
  const [saved, setSaved] = useState<RouterConfig | null>(null);
  const [meta, setMeta] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [prompt, setPrompt] = useState(
    "Polish this dashboard in App.tsx — responsive, premium layout",
  );
  const [classifyResult, setClassifyResult] = useState<Record<string, unknown> | null>(null);
  const [classifying, setClassifying] = useState(false);
  const [logs, setLogs] = useState<Record<string, unknown>[]>([]);

  const dirty = useMemo(() => {
    if (!config || !saved) return false;
    return JSON.stringify(config) !== JSON.stringify(saved);
  }, [config, saved]);

  const modelList = useMemo(() => {
    if (!config?.models || typeof config.models !== "object") return [] as string[];
    const buckets = config.models as Record<string, string[]>;
    return [...new Set(Object.values(buckets).flat())].sort();
  }, [config]);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [m, c] = await Promise.all([fetchMeta(), fetchConfig()]);
      setMeta(m);
      setConfig(c.config);
      setSaved(structuredClone(c.config));
      if (typeof m.quota_mode === "string") setQuotaMode(m.quota_mode);
    } catch (e) {
      setError(String(e));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 2800);
    return () => clearTimeout(t);
  }, [toast]);

  const runClassify = useCallback(async () => {
    setClassifying(true);
    setError(null);
    try {
      const res = await classify(prompt, quotaMode);
      setClassifyResult(res);
    } catch (e) {
      setError(String(e));
    } finally {
      setClassifying(false);
    }
  }, [prompt, quotaMode]);

  useEffect(() => {
    if (tab !== "play") return;
    const t = setTimeout(() => void runClassify(), 280);
    return () => clearTimeout(t);
  }, [tab, prompt, quotaMode, config, runClassify]);

  const save = async () => {
    if (!config) return;
    setError(null);
    try {
      const runtime = { ...(config.runtime as object), quota_mode: quotaMode };
      const next = { ...config, runtime };
      await applyConfig(next);
      setConfig(next);
      setSaved(structuredClone(next));
      setToast("Saved to router.yaml");
      await load();
    } catch (e) {
      setError(String(e));
    }
  };

  const revert = () => {
    if (saved) setConfig(structuredClone(saved));
  };

  const updateRoute = (task: string, patch: Partial<RouteRow>) => {
    if (!config) return;
    const routes = { ...(config.routes as Record<string, RouteRow>) };
    routes[task] = { ...routes[task], ...patch };
    setConfig({ ...config, routes });
  };

  const updateBias = (patch: Partial<Bias>) => {
    if (!config) return;
    const bias = { ...(config.routing_bias as Bias), ...patch };
    setConfig({ ...config, routing_bias: bias });
  };

  const updateComplexity = (patch: Partial<Complexity>) => {
    if (!config) return;
    const clf = config.classifier as Record<string, unknown>;
    const complexity = { ...(clf.complexity as Complexity), ...patch };
    setConfig({ ...config, classifier: { ...clf, complexity } });
  };

  const bias = (config?.routing_bias as Bias) || {
    visual_quality: 0,
    debug_depth: 0,
    cost_saving: 0,
    safety_strictness: 0.9,
  };

  const complexity = ((config?.classifier as Record<string, unknown>)?.complexity as Complexity) || {
    token_tiny_max: 4000,
    token_medium_min: 15000,
    token_hard_min: 60000,
    token_repo_wide_min: 180000,
    files_hard_min: 4,
    files_repo_wide_min: 8,
    failure_recovery_min_count: 2,
  };

  return (
    <div className={`app ${dirty ? "dirty" : ""}`}>
      <nav className="nav">
        <div className="brand">Signal Router</div>
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            className={tab === t.id ? "active" : ""}
            onClick={() => {
              setTab(t.id);
              if (t.id === "logs") void fetchLogs().then((r) => setLogs(r.entries || []));
            }}
          >
            {t.label}
          </button>
        ))}
      </nav>

      <div className="main">
        <div className="topbar">
          <input
            type="password"
            value={apiKey}
            onChange={(e) => {
              setApiKeyState(e.target.value);
              setApiKey(e.target.value);
            }}
            aria-label="API key"
          />
          <div className="seg" role="group" aria-label="Quota mode">
            {(["normal", "conserve", "emergency"] as const).map((m) => (
              <button
                key={m}
                type="button"
                className={quotaMode === m ? "on" : ""}
                onClick={() => setQuotaMode(m)}
              >
                {m}
              </button>
            ))}
          </div>
          <button type="button" className="btn ghost" onClick={() => void load()}>
            Reload
          </button>
          <button type="button" className="btn ghost" onClick={revert} disabled={!dirty}>
            Revert
          </button>
          <button
            type="button"
            className="btn"
            onClick={() => config && downloadYaml(config)}
            disabled={!config}
          >
            Export JSON
          </button>
          <button type="button" className="btn" onClick={() => void save()} disabled={!dirty || !meta?.write_enabled}>
            Apply
          </button>
        </div>

        {error && <p className="err">{error}</p>}
        {meta && (
          <p className="rules" style={{ marginTop: 0 }}>
            {String(meta.config_path)} · write {meta.write_enabled ? "on" : "off"}
          </p>
        )}

        {tab === "play" && (
          <div className="panel">
            <label htmlFor="prompt">Prompt</label>
            <textarea id="prompt" value={prompt} onChange={(e) => setPrompt(e.target.value)} />
            <button type="button" className="btn" onClick={() => void runClassify()} disabled={classifying}>
              {classifying ? "Analyzing…" : "Classify"}
            </button>
            {classifyResult && (
              <>
                <div className="chips">
                  <span className="chip">
                    task <strong>{String((classifyResult.classification as Record<string, string>)?.task_type)}</strong>
                  </span>
                  <span className="chip">
                    model <strong>{String((classifyResult.decision as Record<string, string>)?.model)}</strong>
                  </span>
                  <span className="chip">
                    risk <strong>{String((classifyResult.classification as Record<string, string>)?.risk)}</strong>
                  </span>
                  <span className="chip">
                    reason <strong>{String((classifyResult.decision as Record<string, string>)?.reason)}</strong>
                  </span>
                </div>
                <pre className="rules" style={{ marginTop: "1rem" }}>
                  {JSON.stringify(classifyResult.rules_fired, null, 2)}
                </pre>
              </>
            )}
          </div>
        )}

        {tab === "routes" && config && (
          <div className="panel">
            <table className="routes">
              <thead>
                <tr>
                  <th>Task</th>
                  <th>Default</th>
                  <th>Fallback</th>
                  <th>Protected</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(config.routes as Record<string, RouteRow>).map(([task, row]) => (
                  <tr key={task}>
                    <td>{task}</td>
                    <td>
                      <select
                        value={row.default}
                        onChange={(e) => updateRoute(task, { default: e.target.value })}
                      >
                        {modelList.map((m) => (
                          <option key={m} value={m}>
                            {m}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td>
                      <select
                        value={row.fallback || ""}
                        onChange={(e) => updateRoute(task, { fallback: e.target.value || null })}
                      >
                        <option value="">—</option>
                        {modelList.map((m) => (
                          <option key={m} value={m}>
                            {m}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td>
                      <input
                        type="checkbox"
                        checked={row.protected}
                        onChange={(e) => updateRoute(task, { protected: e.target.checked })}
                        aria-label={`${task} protected`}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {tab === "bias" && (
          <div className="panel faders">
            {(
              [
                ["visual_quality", "Visual quality"],
                ["debug_depth", "Debug depth"],
                ["cost_saving", "Cost saving"],
                ["safety_strictness", "Safety"],
              ] as const
            ).map(([key, label]) => (
              <div className="fader" key={key}>
                <label>{label}</label>
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.05}
                  value={bias[key]}
                  onChange={(e) => updateBias({ [key]: Number(e.target.value) } as Partial<Bias>)}
                />
                <div className="val">{bias[key].toFixed(2)}</div>
              </div>
            ))}
          </div>
        )}

        {tab === "thresholds" && (
          <div className="panel faders">
            {(
              [
                ["token_tiny_max", "Tiny max tokens", 1000, 20000],
                ["token_medium_min", "Medium min", 5000, 80000],
                ["token_hard_min", "Hard min", 20000, 120000],
                ["token_repo_wide_min", "Repo-wide min", 50000, 250000],
                ["files_hard_min", "Files hard", 1, 12],
                ["files_repo_wide_min", "Files repo-wide", 2, 20],
                ["failure_recovery_min_count", "Failure signals", 1, 5],
              ] as const
            ).map(([key, label, min, max]) => (
              <div className="fader" key={key}>
                <label>{label}</label>
                <input
                  type="range"
                  min={min}
                  max={max}
                  step={key.includes("token") ? 500 : 1}
                  value={complexity[key]}
                  onChange={(e) =>
                    updateComplexity({ [key]: Number(e.target.value) } as Partial<Complexity>)
                  }
                />
                <div className="val">{complexity[key]}</div>
              </div>
            ))}
          </div>
        )}

        {tab === "logs" && (
          <div className="panel">
            <pre className="rules">{JSON.stringify(logs, null, 2)}</pre>
          </div>
        )}
      </div>
      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}