# DevPilot AI — Multi-Agent Autonomous Software Engineering Pipeline

DevPilot AI is a production-grade multi-agent software engineering team that autonomously converts a software requirement or GitHub issue into an engineering plan, writes clean backend code, runs security audits, validates via pytest suites, reviews code quality, performs self-correction loops, and raises a simulated GitHub Pull Request under human-in-the-loop oversight.

It serves as a comprehensive demonstration of **LangGraph Orchestration**, **Self-Correcting LLM loops**, **Human-in-the-Loop gates**, **Agent Observability**, and **Automated Evaluation Pipelines** for Python-based Agentic AI roles.

---

## 🏗️ System Architecture

DevPilot AI employs a structured state graph pattern orchestrated via **LangGraph**. The workflow enforces strict data structures (validated with Pydantic) passed between specialized agents.

```mermaid
graph TD
    Start([Start Issue]) --> Manager[Manager Agent]
    Manager --> Planner[Planner Agent]
    Planner --> Coder[Backend Engineer]
    Coder --> Security[Security Scan]
    Security --> Tester[Testing Engineer]
    Tester --> Reviewer[Senior Reviewer]
    
    Reviewer -- "Fails Tests / Score < 80 (Retry < 3)" --> Coder
    Reviewer -- "Approved" --> HumanGate[Human Approval Gate]
    
    HumanGate -- "Rejected with Feedback" --> Coder
    HumanGate -- "Approved" --> DocWriter[Documentation Engineer]
    DocWriter --> GitPR[Git & PR Manager]
    GitPR --> End([Simulated PR Raised])
```

---

## 🤖 Agent Matrix & Responsibilities

| Agent / Service | Role & Responsibility | Implementation Path |
| :--- | :--- | :--- |
| **Manager Agent** | Orchestrates State Graph transitions, logs run steps, and tracks latency metrics. | [`manager.py`](file:///backend/app/agents/manager.py) |
| **Planner Agent** | Converts the requirement into a sequence of dependent tasks (JSON DAG). | [`planner.py`](file:///backend/app/agents/planner.py) |
| **Backend Engineer** | Generates source code matching project context and coding style. | [`backend_engineer.py`](file:///backend/app/agents/backend_engineer.py) |
| **Security Engineer** | Scans generated files for vulnerabilities (hardcoded secrets, injection, XSS) and outputs risk levels. | [`security_engineer.py`](file:///backend/app/agents/security_engineer.py) |
| **Testing Engineer** | Generates `pytest` assertions, writes them to file, and executes local test runner. | [`testing_engineer.py`](file:///backend/app/agents/testing_engineer.py) |
| **Code Reviewer** | Performs senior code review, providing scores (0-100), issues lists, and recommendations. | [`reviewer.py`](file:///backend/app/agents/reviewer.py) |
| **Documentation Engineer** | Creates and updates system setup guides or `README.md` logs based on tasks. | [`documentation_engineer.py`](file:///backend/app/agents/documentation_engineer.py) |
| **Git Manager Service** | Creates local git feature branches, commits source updates, and simulates Pull Requests. | [`git_service.py`](file:///backend/app/services/git_service.py) |

---

## ⚡ Core Agentic AI Engineering Patterns

### 1. Stateful Self-Correction Loop
If the `TestingEngineer` catches failures (exit code != 0) or the `Reviewer` rejects the code (score < 80), the state graph routes execution back to the `BackendEngineer`. The error trace and review comments are appended to the agent context. To prevent infinite model executions, this feedback loop is capped at a maximum of **3 retries** in [`planning_graph.py`](file:///backend/app/workflows/planning_graph.py).

### 2. Human-in-the-Loop (HITL) Gate
Sensitive operations (like committing to Git or raising a Pull Request) pause graph execution. The system enters a `WAITING_FOR_APPROVAL` state, displaying files to the user. The user can:
- **Approve**: Resumes graph execution to write documentation and create the Pull Request.
- **Reject & Feedback**: Directs the loop back to the coder with user feedback injected for corrections.

### 3. Automated Agent Benchmarking & Evaluation (Phase 12)
Includes a metrics-driven evaluation harness (`app/utils/evaluator.py`) to systematically measure agent reliability across a suite of software requirements, checking:
- **Task Success Rate (%)**
- **Average Execution Latency (seconds)**
- **Self-Correction Retry Frequency**
- **Review and Security Scores**

---

## 🚀 Getting Started

### Prerequisites
- Python 3.11+
- Node.js 18+
- A Gemini API Key set in `backend/.env`:
  ```env
  GEMINI_API_KEY=your_key_here
  MODEL=gemini-2.5-flash
  ```

---

### Run Locally (Manual Setup)

#### 1. Backend Service (FastAPI)
```bash
cd backend
python -m venv .venv
# Activate virtual environment
# Windows:
.venv\Scripts\activate
# Unix/macOS:
source .venv/bin/activate

pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```
FastAPI Swagger docs are available at: `http://127.0.0.1:8000/docs`

#### 2. Frontend Dashboard (Next.js)
```bash
cd frontend
npm install
npm run dev
```
Dashboard is available at: `http://localhost:3000`

---

### Run via Docker Compose (Recommended)
You can spin up the entire multi-container service (Next.js + FastAPI + hot reload mapping) with one command:
```bash
docker-compose up --build
```
- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8000`

---

## 🧪 Validation & Testing

### Running Unit Tests
To run the automated suite verifying parser JSON validation, filesystem structures, and agent states:
```bash
cd backend
# Make sure .venv is activated
python -m pytest
```

### Running the Evaluator Benchmark (Phase 12 Showcase)
Evaluate the performance and reliability of the multi-agent system:
```bash
cd backend
# Runs simulated evaluations immediately
python -m app.utils.evaluator

# Run with --real to trigger live Gemini model runs (uses API tokens)
python -m app.utils.evaluator --real
```
