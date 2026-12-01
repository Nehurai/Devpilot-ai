"use client";

import { FormEvent, useCallback, useEffect, useRef, useState } from "react";

// ─── Types ─────────────────────────────────────────────────────────────────

type Priority = "LOW" | "MEDIUM" | "HIGH";

type Task = {
  id: number;
  title: string;
  description?: string;
  priority: Priority;
  status: string;
  owner: string;
  estimated_minutes: number;
  depends_on: number[];
};

type GeneratedFile = {
  path: string;
  status: string;
  agent: string;
  task_id: number | null;
};

type TimelineEvent = {
  agent: string;
  status: string;
  started_at: string;
  ended_at: string;
  duration_ms: number;
};

type SecurityReport = { score: number; findings: string[]; risk_level: string };
type ReviewReport   = { score: number; issues: string[]; recommendations: string[]; decision: string };
type TestReport     = { success: boolean; passed_count: number; failed_count: number; output: string };
type GitReport      = { branch: string; commit_sha: string; commit_message: string; pr_url: string; pr_title: string };

type AgentState = {
  issue: string;
  tasks: Task[];
  current_agent: string;
  next_agent: string;
  generated_files: GeneratedFile[];
  logs: string[];
  timeline: TimelineEvent[];
  status: string;
  security_report?: SecurityReport;
  review_report?: ReviewReport;
  test_report?: TestReport;
  git_report?: GitReport;
  approval_status: string;
  approval_feedback?: string;
  retry_count: number;
};

// ─── DAG Node config ───────────────────────────────────────────────────────

type NodeStatus = "idle" | "active" | "done" | "failed" | "waiting";

type DagNode = {
  id: string;
  label: string;
  abbr: string;
  group?: "parallel";
};

const DAG_NODES: DagNode[] = [
  { id: "Manager",           label: "Manager",          abbr: "MGR" },
  { id: "Planner",           label: "Planner",          abbr: "PLN" },
  { id: "BackendEngineer",   label: "Backend Eng",      abbr: "BE",  group: "parallel" },
  { id: "FrontendEngineer",  label: "Frontend Eng",     abbr: "FE",  group: "parallel" },
  { id: "DatabaseEngineer",  label: "Database Eng",     abbr: "DB",  group: "parallel" },
  { id: "TestingEngineer",   label: "Testing",          abbr: "TST" },
  { id: "SecurityEngineer",  label: "Security",         abbr: "SEC" },
  { id: "Reviewer",          label: "Reviewer",         abbr: "RVW" },
  { id: "HumanGate",         label: "Human Gate",       abbr: "HGT" },
  { id: "DocumentationEngineer", label: "Docs",         abbr: "DOC" },
  { id: "GitManager",        label: "GitHub PR",        abbr: "GIT" },
];

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

// ─── Component ─────────────────────────────────────────────────────────────

export default function Home() {
  const [issue, setIssue]           = useState("Build JWT Authentication");
  const [state, setState]           = useState<AgentState | null>(null);
  const [nodeStatuses, setNodeStatuses] = useState<Record<string, NodeStatus>>({});
  const [logs, setLogs]             = useState<string[]>([]);
  const [error, setError]           = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [isLegacyLoading, setIsLegacyLoading] = useState(false);
  const [rejectFeedback, setRejectFeedback] = useState("");
  const [isGateSubmitting, setIsGateSubmitting] = useState(false);
  const [retryCount, setRetryCount] = useState(0);

  // settings
  const [codingStyle, setCodingStyle] = useState("Small, typed modules, minimal dependencies");
  const [architecture, setArchitecture] = useState("FastAPI REST API, Repository Pattern");

  const logsEndRef = useRef<HTMLDivElement>(null);
  const esRef = useRef<EventSource | null>(null);

  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  // ── Node status helpers ─────────────────────────────────────────────────

  const setNode = useCallback((id: string, status: NodeStatus) => {
    setNodeStatuses((prev) => ({ ...prev, [id]: status }));
  }, []);

  const mapEventAgentToNode = (agent: string): string => {
    const map: Record<string, string> = {
      ParallelEngineers: "BackendEngineer",
      "Backend Engineer": "BackendEngineer",
      "Frontend Engineer": "FrontendEngineer",
      "Database Engineer": "DatabaseEngineer",
    };
    return map[agent] ?? agent;
  };

  // ── SSE Streaming ───────────────────────────────────────────────────────

  function startStreaming() {
    setError("");
    setIsStreaming(true);
    setState(null);
    setLogs([]);
    setNodeStatuses({});
    setRetryCount(0);

    setNode("Manager", "active");

    // POST to /stream-workflow using fetch + ReadableStream
    const controller = new AbortController();
    esRef.current = null;

    fetch(`${API_URL}/stream-workflow`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ issue: issue.trim() }),
      signal: controller.signal,
    }).then(async (response) => {
      if (!response.ok || !response.body) {
        setError(`Stream error: ${response.status}`);
        setIsStreaming(false);
        return;
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      const processChunk = (chunk: string) => {
        // SSE format: "event: <name>\ndata: <json>\n\n"
        const lines = chunk.split("\n");
        let eventName = "";
        for (const line of lines) {
          if (line.startsWith("event: ")) {
            eventName = line.slice(7).trim();
          } else if (line.startsWith("data: ")) {
            try {
              const payload = JSON.parse(line.slice(6));
              handleSseEvent(eventName, payload);
            } catch {}
          }
        }
      };

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split("\n\n");
        buffer = parts.pop() ?? "";
        for (const part of parts) {
          if (part.trim()) processChunk(part);
        }
      }

      setIsStreaming(false);
    }).catch((err) => {
      if (err.name !== "AbortError") {
        setError(String(err));
        setIsStreaming(false);
      }
    });

    return () => controller.abort();
  }

  function handleSseEvent(event: string, payload: Record<string, unknown>) {
    switch (event) {
      case "agent_start": {
        const agent = String(payload.agent ?? "");
        if (agent === "ParallelEngineers") {
          setNode("BackendEngineer", "active");
          setNode("FrontendEngineer", "active");
          setNode("DatabaseEngineer", "active");
        } else {
          setNode(mapEventAgentToNode(agent), "active");
        }
        break;
      }
      case "agent_done": {
        const agent = String(payload.agent ?? "");
        if (agent === "ParallelEngineers") {
          setNode("BackendEngineer", "done");
          setNode("FrontendEngineer", "done");
          setNode("DatabaseEngineer", "done");
        } else {
          const nodeFailed =
            (payload.success === false) ||
            (payload.decision === "REJECTED");
          setNode(mapEventAgentToNode(agent), nodeFailed ? "failed" : "done");
        }
        break;
      }
      case "log": {
        const msg = String(payload.message ?? "");
        setLogs((prev) => [...prev, msg]);
        break;
      }
      case "retry": {
        const attempt = Number(payload.attempt ?? 1);
        setRetryCount(attempt);
        // Reset parallel nodes for retry
        setNode("BackendEngineer", "idle");
        setNode("FrontendEngineer", "idle");
        setNode("DatabaseEngineer", "idle");
        setNode("TestingEngineer", "idle");
        setNode("SecurityEngineer", "idle");
        setNode("Reviewer", "idle");
        setLogs((prev) => [...prev, `[Manager] ⟳ Self-correction retry ${attempt}/3`]);
        break;
      }
      case "human_gate": {
        setNode("HumanGate", "active");
        setNode("Manager", "done");
        const rawState = payload.state as AgentState;
        setState(rawState);
        setIsStreaming(false);
        break;
      }
      case "done": {
        const rawState = payload.state as AgentState;
        setState(rawState);
        setNode("GitManager", "done");
        setIsStreaming(false);
        break;
      }
      case "error": {
        setError(String(payload.message ?? "Unknown error"));
        setIsStreaming(false);
        break;
      }
    }
  }

  // ── Legacy plan-only ────────────────────────────────────────────────────

  async function generatePlan(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setIsLegacyLoading(true);
    setState(null);
    setLogs([]);
    setNodeStatuses({});

    try {
      const response = await fetch(`${API_URL}/plan`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ issue: issue.trim() }),
      });
      if (!response.ok) throw new Error(`Plan failed: ${response.status}`);
      const nextState: AgentState = await response.json();
      setState(nextState);
      setLogs(nextState.logs ?? []);
      setNode("Planner", "done");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setIsLegacyLoading(false);
    }
  }

  // ── Human Gate ──────────────────────────────────────────────────────────

  async function approveChanges() {
    if (!state) return;
    setIsGateSubmitting(true);
    try {
      const res = await fetch(`${API_URL}/approve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ state }),
      });
      if (!res.ok) throw new Error(`Approve failed: ${res.status}`);
      const nextState: AgentState = await res.json();
      setState(nextState);
      setLogs((prev) => [...prev, ...nextState.logs]);
      setNode("HumanGate", "done");
      setNode("DocumentationEngineer", "done");
      setNode("GitManager", "done");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval failed.");
    } finally {
      setIsGateSubmitting(false);
    }
  }

  async function rejectChanges() {
    if (!state) return;
    if (!rejectFeedback.trim()) {
      setError("Please provide feedback before rejecting.");
      return;
    }
    setIsGateSubmitting(true);
    try {
      const res = await fetch(`${API_URL}/reject`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ state, feedback: rejectFeedback.trim() }),
      });
      if (!res.ok) throw new Error(`Reject failed: ${res.status}`);
      const nextState: AgentState = await res.json();
      setState(nextState);
      setLogs((prev) => [...prev, ...nextState.logs]);
      setRejectFeedback("");
      setNode("HumanGate", "failed");
      setRetryCount((n) => n + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Rejection failed.");
    } finally {
      setIsGateSubmitting(false);
    }
  }

  // ── Render helpers ──────────────────────────────────────────────────────

  const busy = isStreaming || isLegacyLoading;

  function nodeClass(id: string): string {
    const s = nodeStatuses[id] ?? "idle";
    return `dag-node dag-${s}`;
  }

  const gitReport = state?.git_report;
  const isWaitingForApproval =
    state?.status === "WAITING_FOR_APPROVAL" || state?.approval_status === "PENDING" && state?.status === "WAITING_FOR_APPROVAL";

  return (
    <main className="shell">
      {/* ── Header ── */}
      <header className="topbar">
        <div>
          <p className="eyebrow">v0.4 — Full DAG Autopilot</p>
          <h1>DevPilot AI</h1>
        </div>
        <div className="runtime">
          <span className={busy ? "dot active" : "dot"} />
          {isStreaming
            ? "Streaming pipeline…"
            : isLegacyLoading
            ? "Planning…"
            : state?.status === "WAITING_FOR_APPROVAL"
            ? "⏸ Awaiting approval"
            : state?.status === "completed"
            ? "✅ Complete"
            : "Ready"}
        </div>
      </header>

      <section className="workspace">
        {/* ── Left Panel ── */}
        <section className="panel composer">
          <form onSubmit={generatePlan}>
            <label htmlFor="issue">GitHub Issue / Requirement</label>
            <textarea
              id="issue"
              value={issue}
              onChange={(e) => setIssue(e.target.value)}
              placeholder="e.g. Build JWT Authentication REST endpoints"
              rows={4}
            />

            <div className="config-group" style={{ marginTop: 16 }}>
              <label>System Guideline Memory</label>
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <input
                  type="text"
                  value={codingStyle}
                  onChange={(e) => setCodingStyle(e.target.value)}
                  placeholder="Coding Style"
                />
                <input
                  type="text"
                  value={architecture}
                  onChange={(e) => setArchitecture(e.target.value)}
                  placeholder="Architecture Pattern"
                />
              </div>
            </div>

            <div style={{ display: "flex", gap: 10, marginTop: 14, flexWrap: "wrap" }}>
              <button
                disabled={busy || !issue.trim()}
                type="submit"
                className="btn-secondary"
              >
                {isLegacyLoading ? "Planning…" : "Plan Only"}
              </button>
              <button
                type="button"
                disabled={busy || !issue.trim()}
                onClick={startStreaming}
                className="btn-primary"
              >
                {isStreaming ? "Streaming…" : "▶ Run Full Autopilot"}
              </button>
            </div>
          </form>

          {/* Metrics */}
          <div className="metrics" style={{ marginTop: 20 }}>
            <div><span>Status</span><strong>{state?.status ?? "—"}</strong></div>
            <div><span>Agent</span><strong>{state?.current_agent ?? "—"}</strong></div>
            <div><span>Tasks</span><strong>{state?.tasks?.length ?? 0}</strong></div>
            <div><span>Retries</span><strong>{retryCount}</strong></div>
            <div><span>Files</span><strong>{state?.generated_files?.length ?? 0}</strong></div>
          </div>
        </section>

        {/* ── Right Dashboard ── */}
        <section className="panel plan">
          <div className="section-head">
            <h2>Autonomous DAG Dashboard</h2>
            <span>v0.4 · Full Agent Matrix</span>
          </div>

          {error && <div className="error">{error}</div>}

          {/* DAG Visualization */}
          <div className="dag-container">
            <label className="dag-title">Agent Execution DAG</label>
            <div className="dag-wrapper">

              {/* Row 1: Manager */}
              <div className="dag-row">
                <div className={nodeClass("Manager")}>
                  <div className="dag-abbr">MGR</div>
                  <div className="dag-label">Manager</div>
                </div>
              </div>
              <div className="dag-arrow">↓</div>

              {/* Row 2: Planner */}
              <div className="dag-row">
                <div className={nodeClass("Planner")}>
                  <div className="dag-abbr">PLN</div>
                  <div className="dag-label">Planner</div>
                </div>
              </div>
              <div className="dag-arrow">↓ Task Dependency DAG ↓</div>

              {/* Row 3: Parallel Engineers */}
              <div className="dag-row dag-parallel">
                {(["BackendEngineer","FrontendEngineer","DatabaseEngineer"] as const).map((id) => {
                  const labels: Record<string, [string, string]> = {
                    BackendEngineer:  ["BE", "Backend"],
                    FrontendEngineer: ["FE", "Frontend"],
                    DatabaseEngineer: ["DB", "Database"],
                  };
                  const [abbr, label] = labels[id];
                  return (
                    <div key={id} className={nodeClass(id)}>
                      <div className="dag-abbr">{abbr}</div>
                      <div className="dag-label">{label}</div>
                    </div>
                  );
                })}
              </div>
              <div className="dag-arrow">↓ Join ↓</div>

              {/* Row 4: Testing */}
              <div className="dag-row">
                <div className={nodeClass("TestingEngineer")}>
                  <div className="dag-abbr">TST</div>
                  <div className="dag-label">Testing</div>
                </div>
              </div>
              <div className="dag-arrow">↓</div>

              {/* Row 5: Security */}
              <div className="dag-row">
                <div className={nodeClass("SecurityEngineer")}>
                  <div className="dag-abbr">SEC</div>
                  <div className="dag-label">Security</div>
                </div>
              </div>
              <div className="dag-arrow">↓</div>

              {/* Row 6: Reviewer */}
              <div className="dag-row">
                <div className={nodeClass("Reviewer")}>
                  <div className="dag-abbr">RVW</div>
                  <div className="dag-label">Reviewer</div>
                </div>
              </div>

              {/* Retry/Pass fork */}
              <div className="dag-fork-row">
                <div className="dag-fork-label fail">FAIL → retry</div>
                <div className="dag-fork-label pass">PASS ↓</div>
              </div>

              {/* Row 7: Human Gate */}
              <div className="dag-row">
                <div className={nodeClass("HumanGate")}>
                  <div className="dag-abbr">HGT</div>
                  <div className="dag-label">Human Gate</div>
                </div>
              </div>

              {/* Approve/Reject fork */}
              <div className="dag-fork-row">
                <div className="dag-fork-label fail">REJECT ↺</div>
                <div className="dag-fork-label pass">APPROVE ↓</div>
              </div>

              {/* Row 8: Documentation */}
              <div className="dag-row">
                <div className={nodeClass("DocumentationEngineer")}>
                  <div className="dag-abbr">DOC</div>
                  <div className="dag-label">Documentation</div>
                </div>
              </div>
              <div className="dag-arrow">↓</div>

              {/* Row 9: GitHub PR */}
              <div className="dag-row">
                <div className={nodeClass("GitManager")}>
                  <div className="dag-abbr">GIT</div>
                  <div className="dag-label">GitHub PR</div>
                </div>
              </div>
            </div>
          </div>

          {/* Human Gate Approval Card */}
          {state?.status === "WAITING_FOR_APPROVAL" && (
            <div className="approval-overlay">
              <div className="approval-title">⚠️ Human Approval Requested</div>
              <div className="approval-body">
                The multi-agent team has generated, tested, and reviewed code changes.
                Review the generated files, then approve or reject with feedback.
              </div>
              <textarea
                className="approval-feedback-input"
                rows={3}
                value={rejectFeedback}
                onChange={(e) => setRejectFeedback(e.target.value)}
                placeholder="If rejecting, describe what needs fixing…"
              />
              <div className="approval-actions">
                <button
                  disabled={isGateSubmitting}
                  onClick={approveChanges}
                  className="btn-approve"
                >
                  {isGateSubmitting ? "Submitting…" : "✅ Approve & Create PR"}
                </button>
                <button
                  disabled={isGateSubmitting}
                  onClick={rejectChanges}
                  className="btn-reject"
                >
                  {isGateSubmitting ? "Submitting…" : "❌ Reject & Refactor"}
                </button>
              </div>
            </div>
          )}

          {/* GitHub PR Card */}
          {gitReport && (
            <div className="git-pr-card">
              <div className="git-title">🎉 GitHub Pull Request Raised</div>
              <div style={{ fontSize: 14, color: "#fff", marginTop: 8 }}>
                <strong>Branch:</strong> <code>{gitReport.branch}</code><br />
                <strong>Commit:</strong> <code>{gitReport.commit_message}</code><br />
                {gitReport.commit_sha && gitReport.commit_sha !== "N/A" && (
                  <><strong>SHA:</strong> <code>{gitReport.commit_sha}</code><br /></>
                )}
              </div>
              <a
                href={gitReport.pr_url.split(" ")[0]}
                target="_blank"
                rel="noreferrer"
                className="git-pr-link"
              >
                Open Pull Request →
              </a>
            </div>
          )}

          {/* Quality Reports */}
          {(state?.review_report || state?.security_report) && (
            <div className="report-row">
              {state?.review_report && (
                <div className="report-card">
                  <div
                    className="score-radial"
                    style={{
                      background: `conic-gradient(var(--success) ${state.review_report.score}%, #1e293b 0%)`,
                    }}
                  >
                    <span className="score-radial-value">{state.review_report.score}</span>
                  </div>
                  <div className="report-details">
                    <span className="report-title">Review Score</span>
                    <strong
                      className="report-val"
                      style={{
                        color:
                          state.review_report.decision === "REJECTED"
                            ? "var(--danger)"
                            : "var(--success)",
                      }}
                    >
                      {state.review_report.decision}
                    </strong>
                    {state.review_report.issues.map((issue, idx) => (
                      <li key={idx}>⚠️ {issue}</li>
                    ))}
                  </div>
                </div>
              )}
              {state?.security_report && (
                <div className="report-card">
                  <div
                    className="score-radial"
                    style={{
                      background: `conic-gradient(${
                        state.security_report.risk_level === "HIGH"
                          ? "var(--danger)"
                          : "var(--success)"
                      } ${state.security_report.score}%, #1e293b 0%)`,
                    }}
                  >
                    <span className="score-radial-value">{state.security_report.score}</span>
                  </div>
                  <div className="report-details">
                    <span className="report-title">Security Audit</span>
                    <strong
                      className="report-val"
                      style={{
                        color:
                          state.security_report.risk_level === "HIGH"
                            ? "var(--danger)"
                            : "var(--success)",
                      }}
                    >
                      {state.security_report.risk_level} RISK
                    </strong>
                    {state.security_report.findings.map((f, idx) => (
                      <li key={idx}>🔍 {f}</li>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Test Report */}
          {state?.test_report && (
            <div
              className="report-row"
              style={{ marginTop: 8 }}
            >
              <div
                className="report-card"
                style={{ background: state.test_report.success ? "#0d2b1e" : "#2b0d0d" }}
              >
                <div className="report-details">
                  <span className="report-title">Test Results</span>
                  <strong
                    className="report-val"
                    style={{
                      color: state.test_report.success ? "var(--success)" : "var(--danger)",
                    }}
                  >
                    {state.test_report.success ? "PASSED" : "FAILED"}
                  </strong>
                  <span style={{ fontSize: 12 }}>
                    ✅ {state.test_report.passed_count} passed &nbsp;
                    ❌ {state.test_report.failed_count} failed
                  </span>
                </div>
              </div>
            </div>
          )}

          {/* Task List */}
          {!!state?.tasks?.length && (
            <div className="task-list" style={{ marginTop: 20 }}>
              <div className="section-head compact">
                <h2>Execution Plan Tasks</h2>
                <span>{state.tasks.length} items</span>
              </div>
              {state.tasks.map((task) => (
                <article className="task" key={task.id}>
                  <div className="check">{task.id}</div>
                  <div>
                    <h3>{task.title}</h3>
                    <div className="task-meta">
                      <span>{task.owner}</span>
                      <span>{task.priority}</span>
                      <span>{task.estimated_minutes} min</span>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}

          {/* Generated Files */}
          {!!state?.generated_files?.length && (
            <div className="generated-files" style={{ marginTop: 20 }}>
              <div className="section-head compact">
                <h2>Generated Workspace Files</h2>
                <span>{state.generated_files.length} files</span>
              </div>
              <div className="file-list">
                {state.generated_files.map((file, index) => (
                  <article className="file-row" key={`${file.path}-${index}`}>
                    <div>
                      <strong>{file.path}</strong>
                      <span>
                        {file.status} by {file.agent}
                      </span>
                    </div>
                    <span className="file-task">Task {file.task_id ?? "—"}</span>
                  </article>
                ))}
              </div>
            </div>
          )}

          {/* Timeline */}
          {!!state?.timeline?.length && (
            <div className="timeline" style={{ marginTop: 20 }}>
              <div className="section-head compact">
                <h2>Observability Timeline</h2>
                <span>{state.timeline.length} events</span>
              </div>
              <div className="timeline-list">
                {state.timeline.map((event, index) => (
                  <article className="timeline-event" key={`${event.agent}-${index}`}>
                    <div className="timeline-marker" />
                    <div>
                      <strong>{event.agent}</strong>
                      <span>Status: {event.status}</span>
                    </div>
                    <time>{event.duration_ms} ms</time>
                  </article>
                ))}
              </div>
            </div>
          )}

          {/* Live Log Console */}
          <div className="logs" style={{ marginTop: 20 }}>
            {logs.length > 0 ? logs.join("\n") : "Agent logs will output here."}
            <div ref={logsEndRef} />
          </div>
        </section>
      </section>
    </main>
  );
}
