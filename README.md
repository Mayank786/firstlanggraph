# 🧠 Stateful Agentic AI Research & Orchestration Platform

A production-ready conversational AI agent service built with **LangGraph**, **FastAPI**, **Groq (`llama-3.1-8b-instant`)**, **Tavily Web Search**, and **SQLite**, deployed as a self-healing `systemd` microservice on **AWS EC2 (SUSE Linux)**.

Unlike stateless chatbots that rely solely on static training data and lose context across requests, this platform uses a cyclic state machine to autonomously decide when to query real-time web data versus when to answer from persistent multi-session memory.

🔗 **Live Interactive API Docs:** [http://3.25.104.114:8000](http://3.25.104.114:8000)

---

## ✨ Key Capabilities & Guardrails

* **Autonomous Conditional Routing:** Uses LangGraph (`StateGraph` + `tools_condition`) to dynamically branch between direct LLM inference and live internet search (`TavilySearch`) based on query intent.
* **Persistent Multi-Session Memory:** Powered by LangGraph's `SqliteSaver` checkpointer on EC2's persistent EBS volume. Each user session is isolated via a `thread_id`, preserving conversation history across API calls and server restarts.
* **Context Window & Token Governance:** Implements a sliding-window context slice (`messages[-6:]`) and concise search payloads (`max_results=1`) before inference—retaining full audit logs in SQLite while preventing token-limit (`413`) overflows on long threads.
* **API Security & Abuse Protection:** Exposes validated REST endpoints (`/chat` and `/history/{thread_id}`) with IP-based rate limiting (20 requests/hour) and `X-Forwarded-For` support.
* **Production OS Hardening:** Deployed under `/opt/langgraph-agent` on SELinux-hardened SUSE Linux Enterprise Server (SLES) using a dedicated `systemd` unit (`Restart=always`) and restricted `.env` permissions (`chmod 600`).

---

## 🏗️ System Architecture

```text
  [Client Request: message + thread_id]
                    │
                    ▼
       ┌─────────────────────────┐
       │      FastAPI Server     │  ◄── Pydantic Validation & IP Rate Limiter (20 req/hr)
       └────────────┬────────────┘
                    │
                    ▼
       ┌─────────────────────────┐       Needs live facts?       ┌─────────────────────────┐
       │       Model Node        │ ─────────── Yes ────────────► │       Tools Node        │
       │  (llama-3.1-8b-instant) │ ◄────── Search Results ────── │     (Tavily Search)     │
       │  [Sliding Window: -6]   │                               └─────────────────────────┘
       └────────────┬────────────┘
                    │
             No (Direct Reply)
                    │
                    ▼
       ┌─────────────────────────┐
       │     SQLite Checkpointer │  ◄── Persists full thread state on EC2 EBS disk
       └────────────┬────────────┘
                    │
                    ▼
           [JSON API Response]
```

---

## 🛠️ Tech Stack

* **Agent Orchestration:** LangGraph (`StateGraph`, `ToolNode`, `tools_condition`, `SqliteSaver`)
* **LLM & Tool Integrations:** Groq (`llama-3.1-8b-instant`), Tavily Search (`langchain-tavily`)
* **API & Validation:** FastAPI, Uvicorn, Pydantic v2
* **Cloud & OS Infrastructure:** AWS EC2 (SUSE Linux / SLES), Python 3.13, `systemd`, SELinux, AWS Security Groups

---

## 🚀 Deployment & Operations (AWS EC2)

### 1. Project Layout (`/opt/langgraph-agent`)
```text
/opt/langgraph-agent/
├── graph.py             # LangGraph state schema, sliding-window model node, Tavily tool, SQLite checkpointer
├── main.py              # FastAPI endpoints (/chat, /history), Swagger redirect, and IP rate limiter
├── requirements.txt     # Python dependencies
├── .env                 # Environment secrets (GROQ_API_KEY, TAVILY_API_KEY) - excluded from Git
└── chat_memory.sqlite   # Persistent SQLite state database (auto-generated on startup)
```

### 2. Local or Server Setup
```bash
git clone https://github.com/Mayank786/firstlanggraph.git langgraph-agent
cd langgraph-agent

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file with your API keys:
```env
GROQ_API_KEY=your_groq_api_key
TAVILY_API_KEY=your_tavily_api_key
```

Run locally for testing:
```bash
set -a && source .env && set +a
uvicorn main:app --host 0.0.0.0 --port 8000
```

### 3. Production Service Management (`systemd`)
The service is configured at `/etc/systemd/system/langgraph.service` to start automatically on EC2 boot and recover from failures:
```bash
sudo systemctl status langgraph     # Check service health
sudo systemctl restart langgraph    # Restart after code or .env updates
sudo journalctl -u langgraph -f     # Stream live application logs
```

---

## 🧪 API Usage & Testing

Open `http://3.25.104.114:8000` in your browser or test via `curl`:

### 1. Send a Chat Message (`POST /chat`)
```bash
curl -X POST "http://3.25.104.114:8000" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Hi, I am Mayank. Give me today'\''s top news in India.",
    "thread_id": "session-101"
  }'
```

### 2. Verify Cross-Turn Memory (`POST /chat`)
```bash
curl -X POST "http://3.25.104.114:8000" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What is my name?",
    "thread_id": "session-101"
  }'
```

### 3. Inspect Saved State (`GET /history/{thread_id}`)
```bash
curl "http://3.25.104.114:8000"
```

---

## 🔮 Enterprise Scaling Roadmap

* **Container & Kubernetes Orchestration:** Package with Docker and deploy on AWS EKS / Azure AKS with Horizontal Pod Autoscaling (HPA) and Nginx/Istio Ingress with TLS.
* **Distributed State & Rate Limiting:** Migrate from single-node `SqliteSaver` to managed PostgreSQL (`PostgresSaver`) and Redis-backed rate limiting for multi-replica horizontal scaling.
* **Observability & Governance:** Add OpenTelemetry / Prometheus metrics to monitor token consumption, tool-call latency, and guardrail triggers.
