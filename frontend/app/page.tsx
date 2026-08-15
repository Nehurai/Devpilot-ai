"use client";

import { FormEvent, useMemo, useState } from "react";

type Task = {
  id: number;
  title: string;
  description?: string;
  priority: "LOW" | "MEDIUM" | "HIGH";
  status: string;
  owner: string;
  estimated_minutes: number;
  depends_on: number[];
};

type SecurityReport = {
  score: number;
  findings: string[];
  risk_level: string;
};

type ReviewReport = {
  score: number;
  issues: string[];
  recommendations: string[];
  decision: string;
};

type TestReport = {
  success: boolean;
  passed_count: number;
  failed_count: number;
  output: string;
};

type GitReport = {
  branch: string;
  commit_message: string;
  pr_url: string;
};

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

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export default function Home() {
  const [issue, setIssue] = useState("Build JWT Authentication");
  const [state, setState] = useState<AgentState | null>(null);
  const [generatedFiles, setGeneratedFiles] = useState<GeneratedFile[]>([]);
  const [selectedTaskId, setSelectedTaskId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isGeneratingFile, setIsGeneratingFile] = useState(false);
  const [isPipelineRunning, setIsPipelineRunning] = useState(false);
  
  // Custom Memory / Guideline settings
  const [codingStyle, setCodingStyle] = useState("Small, typed modules, minimal dependencies");
  const [architecture, setArchitecture] = useState("FastAPI REST API, Repository Pattern");
  
  // Human gate state
  const [rejectFeedback, setRejectFeedback] = useState("");
  const [isGateSubmitting, setIsGateSubmitting] = useState(false);

  const totalMinutes = useMemo(() => {
    return state?.tasks.reduce((total, task) => total + task.estimated_minutes, 0) ?? 0;
  }, [state]);

  // legacy v0.2 Generate Plan
  async function generatePlan(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setIsLoading(true);
    setState(null);
    setGeneratedFiles([]);

    try {
      const response = await fetch(`${API_URL}/plan`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ issue: issue.trim() }),
      });

      if (!response.ok) {
        throw new Error(`Plan request failed with status ${response.status}`);
      }

      const nextState: AgentState = await response.json();
      setState(nextState);
      setGeneratedFiles(nextState.generated_files ?? []);
      setSelectedTaskId(nextState.tasks.find((task) => task.owner === "BackendEngineer")?.id ?? null);
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Something went wrong.");
    } finally {
      setIsLoading(false);
    }
  }

  // Phase 8: Run Full Autonomous Multi-Agent Pipeline
  async function runAutonomousPipeline() {
    setError("");
    setIsPipelineRunning(true);
    setState(null);
    setGeneratedFiles([]);

    try {
      const response = await fetch(`${API_URL}/run-full-workflow`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          issue: issue.trim(),
          context: {
            project_type: architecture,
            coding_style: codingStyle,
            language: "Python",
            framework: "FastAPI",
            output_directory: "generated",
          }
        }),
      });

      if (!response.ok) {
        throw new Error(`Pipeline run failed with status ${response.status}`);
      }

      const nextState: AgentState = await response.json();
      setState(nextState);
      setGeneratedFiles(nextState.generated_files ?? []);
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Autonomous workflow failed.");
    } finally {
      setIsPipelineRunning(false);
    }
  }

  // Phase 9: Human Gate - Approve changes
  async function approveChanges() {
    if (!state) return;
    setError("");
    setIsGateSubmitting(true);

    try {
      const response = await fetch(`${API_URL}/approve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ state }),
      });

      if (!response.ok) {
        throw new Error(`Approval submission failed with status ${response.status}`);
      }

      const nextState: AgentState = await response.json();
      setState(nextState);
      setGeneratedFiles(nextState.generated_files ?? []);
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Approval request failed.");
    } finally {
      setIsGateSubmitting(false);
    }
  }

  // Phase 9: Human Gate - Reject changes with feedback
  async function rejectChanges() {
    if (!state) return;
    if (!rejectFeedback.trim()) {
      setError("Please provide feedback for the rejection.");
      return;
    }
    setError("");
    setIsGateSubmitting(true);

    try {
      const response = await fetch(`${API_URL}/reject`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ state, feedback: rejectFeedback.trim() }),
      });

      if (!response.ok) {
        throw new Error(`Rejection submission failed with status ${response.status}`);
      }

      const nextState: AgentState = await response.json();
      setState(nextState);
      setGeneratedFiles(nextState.generated_files ?? []);
      setRejectFeedback("");
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Rejection request failed.");
    } finally {
      setIsGateSubmitting(false);
    }
  }

  // legacy v0.2 Single File Generation
  async function generateFileForTask(task: Task) {
    setError("");
    setIsGeneratingFile(true);
    setSelectedTaskId(task.id);

    try {
      const response = await fetch(`${API_URL}/generate-file`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          issue: state?.issue ?? issue.trim(),
          task,
          context: {
            project_type: architecture,
            language: "Python",
            framework: "FastAPI",
            output_directory: "generated",
            coding_style: codingStyle,
          },
        }),
      });

      if (!response.ok) {
        throw new Error(`File generation failed with status ${response.status}`);
      }

      const nextState: AgentState = await response.json();
      const returnedFiles = nextState.generated_files ?? [];
      setGeneratedFiles((files) => [...files, ...returnedFiles]);
      setState((currentState) => {
        if (!currentState) {
          return nextState;
        }
        return {
          ...currentState,
          logs: [...currentState.logs, ...nextState.logs],
          timeline: [...currentState.timeline, ...nextState.timeline],
          generated_files: [...currentState.generated_files, ...returnedFiles],
          current_agent: nextState.current_agent,
          next_agent: nextState.next_agent,
          status: nextState.status,
        };
      });
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Something went wrong.");
    } finally {
      setIsGeneratingFile(false);
    }
  }

  // Active Node computation for pipeline
  const activeAgent = state?.current_agent || "";
  const pipelineStatus = state?.status || "";

  return (
    <main className="shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">v0.3 Multi-Agent Autopilot</p>
          <h1>DevPilot AI</h1>
        </div>
        <div className="runtime">
          <span className={(isLoading || isPipelineRunning) ? "dot active" : "dot"} />
          {isLoading ? "Planning" : isPipelineRunning ? "Running Pipeline" : "Ready"}
        </div>
      </header>

      <section className="workspace">
        {/* Left Control Panel */}
        <section className="panel composer">
          <form onSubmit={generatePlan}>
            <label htmlFor="issue">GitHub Issue / Requirement</label>
            <textarea
              id="issue"
              value={issue}
              onChange={(event) => setIssue(event.target.value)}
              placeholder="e.g. Build JWT Authentication REST endpoints"
            />
            
            {/* Custom Guidelines Settings (Memory Phase 10) */}
            <div className="config-group" style={{marginTop: "16px"}}>
              <label>System Guideline Memory</label>
              <div style={{display: "flex", flexDirection: "column", gap: "8px"}}>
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

            <div style={{display: "flex", gap: "10px", marginTop: "14px"}}>
              <button disabled={isLoading || isPipelineRunning || !issue.trim()} type="submit" className="btn-secondary">
                {isLoading ? "Planning..." : "Generate Plan"}
              </button>
              <button 
                type="button" 
                disabled={isLoading || isPipelineRunning || !issue.trim()} 
                onClick={runAutonomousPipeline} 
                className="btn-primary"
              >
                {isPipelineRunning ? "Running Agents..." : "Run Autopilot"}
              </button>
            </div>
          </form>

          {/* Observability Metrics Card */}
          <div className="metrics">
            <div>
              <span>Status</span>
              <strong>{state?.status ?? "-"}</strong>
            </div>
            <div>
              <span>Current Agent</span>
              <strong>{state?.current_agent ?? "-"}</strong>
            </div>
            <div>
              <span>Tasks</span>
              <strong>{state?.tasks.length ?? 0}</strong>
            </div>
            <div>
              <span>Estimate</span>
              <strong>{totalMinutes ? `${totalMinutes}m` : "-"}</strong>
            </div>
          </div>
        </section>

        {/* Right Dashboard Panel */}
        <section className="panel plan">
          <div className="section-head">
            <h2>Autonomous Dashboard</h2>
            <span>v0.3 Agent Matrix</span>
          </div>

          {error ? <div className="error">{error}</div> : null}

          {/* Agent Flowchart Pipeline Visualization (Phase 11) */}
          {state && (
            <div className="pipeline-container">
              <label>Agent Execution Pipeline</label>
              <div className="pipeline-flow">
                <div className="pipeline-node">
                  <div className={`node-circle ${activeAgent === "Planner" ? "active" : pipelineStatus !== "planning" ? "completed" : ""}`}>PL</div>
                  <div className="node-label">Planner</div>
                </div>
                <div className="pipeline-line" />
                <div className="pipeline-node">
                  <div className={`node-circle ${activeAgent === "BackendEngineer" ? "active" : (pipelineStatus === "completed" || pipelineStatus === "WAITING_FOR_APPROVAL") ? "completed" : ""}`}>BE</div>
                  <div className="node-label">Coder</div>
                </div>
                <div className="pipeline-line" />
                <div className="pipeline-node">
                  <div className={`node-circle ${activeAgent === "SecurityEngineer" ? "active" : (pipelineStatus === "completed" || pipelineStatus === "WAITING_FOR_APPROVAL") ? "completed" : ""}`}>SC</div>
                  <div className="node-label">Security</div>
                </div>
                <div className="pipeline-line" />
                <div className="pipeline-node">
                  <div className={`node-circle ${activeAgent === "TestingEngineer" ? "active" : (pipelineStatus === "completed" || pipelineStatus === "WAITING_FOR_APPROVAL") ? "completed" : ""}`}>TE</div>
                  <div className="node-label">Tester</div>
                </div>
                <div className="pipeline-line" />
                <div className="pipeline-node">
                  <div className={`node-circle ${activeAgent === "Reviewer" ? "active" : (pipelineStatus === "completed" || pipelineStatus === "WAITING_FOR_APPROVAL") ? "completed" : ""}`}>RV</div>
                  <div className="node-label">Reviewer</div>
                </div>
                <div className="pipeline-line" />
                <div className="pipeline-node">
                  <div className={`node-circle ${pipelineStatus === "WAITING_FOR_APPROVAL" ? "active" : pipelineStatus === "completed" ? "completed" : ""}`}>HG</div>
                  <div className="node-label">Gate</div>
                </div>
                <div className="pipeline-line" />
                <div className="pipeline-node">
                  <div className={`node-circle ${activeAgent === "DocumentationEngineer" ? "active" : pipelineStatus === "completed" ? "completed" : ""}`}>DC</div>
                  <div className="node-label">Docs</div>
                </div>
              </div>
            </div>
          )}

          {/* Human-in-the-Loop Dialog Gate (Phase 9) */}
          {state?.status === "WAITING_FOR_APPROVAL" && (
            <div className="approval-overlay">
              <div className="approval-title">
                <span>⚠️ Human Approval Requested</span>
              </div>
              <div className="approval-body">
                The multi-agent team has generated, tested, and reviewed code changes. Please review the generated files and select an action below. If you reject the changes, describe what needs fixing.
              </div>
              <textarea
                className="approval-feedback-input"
                rows={2}
                value={rejectFeedback}
                onChange={(e) => setRejectFeedback(e.target.value)}
                placeholder="Describe what needs to be fixed if rejecting (e.g. Use a stronger secret key pattern)"
              />
              <div className="approval-actions">
                <button 
                  disabled={isGateSubmitting} 
                  onClick={approveChanges} 
                  className="btn-approve"
                >
                  {isGateSubmitting ? "Submitting..." : "Approve & PR"}
                </button>
                <button 
                  disabled={isGateSubmitting} 
                  onClick={rejectChanges} 
                  className="btn-reject"
                >
                  {isGateSubmitting ? "Submitting..." : "Reject & Refactor"}
                </button>
              </div>
            </div>
          )}

          {/* GitHub PR Result Panel (Phase 8) */}
          {state?.git_report && (
            <div className="git-pr-card">
              <div className="git-title">
                <span>🎉 Git Pull Request Raised</span>
              </div>
              <div style={{fontSize: "14px", color: "#ffffff"}}>
                <strong>Branch:</strong> <code>{state.git_report.branch}</code> <br />
                <strong>Commit Message:</strong> <code>{state.git_report.commit_message}</code>
              </div>
              <a href={state.git_report.pr_url} target="_blank" rel="noreferrer" className="git-pr-link">
                Open Simulated Pull Request
              </a>
            </div>
          )}

          {/* Quality & Security Audit Scores (Phases 4, 5) */}
          {state && (state.review_report || state.security_report) && (
            <div className="report-row">
              {state.review_report && (
                <div className="report-card">
                  <div className="score-radial">
                    <span className="score-radial-value">{state.review_report.score}</span>
                  </div>
                  <div className="report-details">
                    <span className="report-title">Review Score</span>
                    <strong className="report-val">{state.review_report.decision}</strong>
                    {state.review_report.issues.length > 0 && (
                      <ul>
                        {state.review_report.issues.map((issue, idx) => (
                          <li key={idx}>⚠️ {issue}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              )}

              {state.security_report && (
                <div className="report-card">
                  <div className="score-radial" style={{background: `conic-gradient(${state.security_report.risk_level === "HIGH" ? "var(--danger)" : "var(--success)"} 0%, #1e293b 0%)`}}>
                    <span className="score-radial-value">{state.security_report.score}</span>
                  </div>
                  <div className="report-details">
                    <span className="report-title">Security Audit</span>
                    <strong className="report-val" style={{color: state.security_report.risk_level === "HIGH" ? "var(--danger)" : "var(--success)"}}>{state.security_report.risk_level} RISK</strong>
                    {state.security_report.findings.length > 0 && (
                      <ul>
                        {state.security_report.findings.map((f, idx) => (
                          <li key={idx}>🔍 {f}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Tasks List */}
          <div className="task-list">
            <div className="section-head compact" style={{border: 0, paddingLeft: 0, paddingRight: 0}}>
              <h2>Execution Plan Tasks</h2>
              <span>{state?.tasks.length ?? 0} items</span>
            </div>
            {state?.tasks.length ? (
              state.tasks.map((task) => (
                <article className="task" key={task.id}>
                  <div className="check">{task.id}</div>
                  <div>
                    <h3>{task.title}</h3>
                    <div className="task-meta">
                      <span>{task.owner}</span>
                      <span>{task.priority}</span>
                      <span>{task.estimated_minutes} min</span>
                    </div>
                    {task.owner === "BackendEngineer" && !state.git_report && (
                      <button
                        className="task-action btn-secondary"
                        disabled={isGeneratingFile || isPipelineRunning}
                        onClick={() => generateFileForTask(task)}
                        type="button"
                      >
                        {isGeneratingFile && selectedTaskId === task.id ? "Generating..." : "Generate Code"}
                      </button>
                    )}
                  </div>
                </article>
              ))
            ) : (
              <div className="empty">Enter an issue and click Generate Plan or Run Autopilot.</div>
            )}
          </div>

          {/* Generated Files */}
          <div className="generated-files">
            <div className="section-head compact">
              <h2>Generated Workspace Files</h2>
              <span>{generatedFiles.length} files</span>
            </div>
            <div className="file-list">
              {generatedFiles.length ? (
                generatedFiles.map((file, index) => (
                  <article className="file-row" key={`${file.path}-${index}`}>
                    <div>
                      <strong>{file.path}</strong>
                      <span>
                        {file.status} by {file.agent}
                      </span>
                    </div>
                    <span className="file-task">Task {file.task_id ?? "-"}</span>
                  </article>
                ))
              ) : (
                <div className="empty file-empty">No workspace files generated yet.</div>
              )}
            </div>
          </div>

          {/* Observability Execution Timeline (Phase 11) */}
          <div className="timeline">
            <div className="section-head compact">
              <h2>Observability Execution Timeline</h2>
              <span>{state?.timeline.length ?? 0} events</span>
            </div>
            <div className="timeline-list">
              {state?.timeline.length ? (
                state.timeline.map((event, index) => (
                  <article className="timeline-event" key={`${event.agent}-${index}`}>
                    <div className="timeline-marker" />
                    <div>
                      <strong>{event.agent} Agent</strong>
                      <span>Status: {event.status}</span>
                    </div>
                    <time>{event.duration_ms} ms</time>
                  </article>
                ))
              ) : (
                <div className="empty timeline-empty">No performance data captured.</div>
              )}
            </div>
          </div>

          {/* Console Log Panel */}
          <div className="logs">
            {(state?.logs.length ? state.logs : ["Agent logs will output here."]).join("\n")}
          </div>
        </section>
      </section>
    </main>
  );
}
