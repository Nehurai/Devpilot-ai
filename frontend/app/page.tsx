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

type AgentState = {
  issue: string;
  tasks: Task[];
  current_agent: string;
  next_agent: string;
  generated_files: GeneratedFile[];
  logs: string[];
  timeline: TimelineEvent[];
  status: string;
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

  const totalMinutes = useMemo(() => {
    return state?.tasks.reduce((total, task) => total + task.estimated_minutes, 0) ?? 0;
  }, [state]);

  async function generatePlan(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setIsLoading(true);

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
            project_type: "FastAPI REST API",
            language: "Python",
            framework: "FastAPI",
            output_directory: "generated",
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

  return (
    <main className="shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">v0.2 MVP</p>
          <h1>DevPilot AI</h1>
        </div>
        <div className="runtime">
          <span className={isLoading ? "dot active" : "dot"} />
          {isLoading ? "Planning" : "Ready"}
        </div>
      </header>

      <section className="workspace">
        <form className="composer panel" onSubmit={generatePlan}>
          <label htmlFor="issue">Issue</label>
          <textarea
            id="issue"
            value={issue}
            onChange={(event) => setIssue(event.target.value)}
            placeholder="Implement JWT authentication"
          />
          <button disabled={isLoading || !issue.trim()} type="submit">
            {isLoading ? "Generating..." : "Generate Plan"}
          </button>

          <div className="metrics">
            <div>
              <span>Status</span>
              <strong>{state?.status ?? "-"}</strong>
            </div>
            <div>
              <span>Next Agent</span>
              <strong>{state?.next_agent ?? "-"}</strong>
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
        </form>

        <section className="panel plan">
          <div className="section-head">
            <h2>Execution Plan</h2>
            <span>{state ? `${state.tasks.length} tasks` : "Waiting"}</span>
          </div>

          {error ? <div className="error">{error}</div> : null}

          <div className="task-list">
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
                      <span>Depends: {task.depends_on.length ? task.depends_on.join(", ") : "None"}</span>
                    </div>
                    {task.owner === "BackendEngineer" ? (
                      <button
                        className="task-action"
                        disabled={isGeneratingFile}
                        onClick={() => generateFileForTask(task)}
                        type="button"
                      >
                        {isGeneratingFile && selectedTaskId === task.id ? "Generating File..." : "Generate File"}
                      </button>
                    ) : null}
                  </div>
                </article>
              ))
            ) : (
              <div className="empty">Enter an issue and generate the first engineering plan.</div>
            )}
          </div>

          <div className="generated-files">
            <div className="section-head compact">
              <h2>Generated Files</h2>
              <span>{generatedFiles.length ? `${generatedFiles.length} files` : "Waiting"}</span>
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
                <div className="empty file-empty">Select a backend task to generate a file.</div>
              )}
            </div>
          </div>

          <div className="timeline">
            <div className="section-head compact">
              <h2>Execution Timeline</h2>
              <span>{state?.timeline.length ? `${state.timeline.length} events` : "Waiting"}</span>
            </div>
            <div className="timeline-list">
              {state?.timeline.length ? (
                state.timeline.map((event, index) => (
                  <article className="timeline-event" key={`${event.agent}-${index}`}>
                    <div className="timeline-marker" />
                    <div>
                      <strong>{event.agent}</strong>
                      <span>{event.status}</span>
                    </div>
                    <time>{event.duration_ms} ms</time>
                  </article>
                ))
              ) : (
                <div className="empty timeline-empty">No agent events yet.</div>
              )}
            </div>
          </div>

          <div className="logs">
            {(state?.logs.length ? state.logs : ["Logs will appear here."]).join("\n")}
          </div>
        </section>
      </section>
    </main>
  );
}
