# 🐝 BeexxAI — Enterprise AI Orchestration Platform

<div align="center">
  <img src="https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi" alt="FastAPI">
  <img src="https://img.shields.io/badge/LangChain-121212?style=for-the-badge&logo=chainlink" alt="LangChain">
  <img src="https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker">
  <img src="https://img.shields.io/badge/Python-3.13+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite">
</div>

---

## 🚀 Overview

**BeexxAI** is a high-performance, enterprise-grade AI orchestration platform. It integrates a hybrid intent classifier, RAG (Retrieval-Augmented Generation) over ENS security documents, and real-time monitoring via WebSockets.

The application features a **Cyberpunk Glassmorphism SPA** frontend with seamless streaming responses and a robust administrative dashboard.

---

## ✨ Key Features

- 🤖 **Multi-Agent Orchestration**: Specialized sub-agents for RAG, Climate (via MCP), and generic tasks.
- ⚡ **Hybrid Intent Classifier**: Minimizes token consumption by using heuristic rules before falling back to LLM.
- 📚 **Advanced RAG Pipeline**: Semantic search on ENS documents using ChromaDB and HuggingFace embeddings.
- 🌐 **MCP Integration**: Real-time weather data fetching using the Model Context Protocol.
- 📡 **Real-time Monitoring**: WebSocket-powered admin dashboard for tracking latency, tokens, and costs.
- 🔐 **Enterprise Security**: JWT-based authentication (HttpOnly cookies), Bcrypt password hashing, and Role-Based Access Control (RBAC).
- 🌊 **SSE Streaming**: Fluid chat experience using Server-Sent Events for token-by-token generation.

---

## 🏗️ Architecture

```mermaid
graph TD
    User((Client Browser)) -- "SSE/WebSocket/HTTP" --> API[FastAPI Server]
    
    subgraph "Core Orchestrator"
        API --> Orchestrator{Agent Orchestrator}
        Orchestrator --> Classifier[Intent Classifier]
        Classifier -- "Fast Rule" --> Response
        Classifier -- "LLM Fallback" --> LLM
    end

    subgraph "Specialized Sub-Agents"
        Orchestrator --> RAG_Agent[RAG Sub-Agent]
        Orchestrator --> Climate_Agent[Climate Sub-Agent]
        Climate_Agent --> MCP[MCP Server]
    end

    subgraph "Storage & Tools"
        RAG_Agent --> Chroma[ChromaDB]
        Orchestrator --> Memory[SQLite History]
        Orchestrator --> Tools[Calculator / Time Tool]
    end
```

---

## 🛠️ Tech Stack

| Component | Technology |
|---|---|
| **Backend** | Python 3.13, FastAPI, Uvicorn |
| **Frontend** | Vanilla JS, HTML5, CSS3 (Glassmorphism) |
| **AI Framework** | LangChain, LangGraph |
| **Vector DB** | ChromaDB (Persistent) |
| **Embeddings** | sentence-transformers (all-MiniLM-L6-v2) |
| **MCP** | FastMCP, langchain-mcp-adapters |
| **Database** | SQLite3 |
| **Auth** | JWT (PyJWT), bcrypt |

---

## 📂 Project Structure

```text
.
├── app/
│   ├── main.py                # FastAPI Entry Point
│   ├── agents/                # Orchestrator & Sub-agents
│   ├── routers/               # Auth, Chat, Dashboard & Pages
│   ├── utils/                 # Logic, Memory, LLM Factory
│   ├── static/                # Cyberpunk Frontend Assets
│   ├── tools/                 # RAG indexing, Calc, Time
│   └── mcp/                   # MCP Climate Server
├── documents/                 # PDF/Docs for RAG
├── db_chroma/                 # Vector Store Persistence
├── memory/                    # SQLite Database
└── .gitignore                 # Exclusion rules
```

---

## 🚦 Getting Started

### Prerequisites
- Python 3.13+
- Docker & Docker Compose (optional)

### Configuration
Create an `.env` file in `app/utils/.env` (use `.env.example` as reference):

```env
OPENAI_API_KEY=sk-or-v1-...
BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=openai/gpt-3.5-turbo
SECRET_KEY=your_secure_secret
```

### Installation

#### Using Docker (Recommended)
```bash
docker-compose up --build
```

#### Manual Setup
```bash
cd app
pip install -r requirements.txt
python main.py
```

---

## 📊 Administrative Dashboard

The platform includes a specialized `/dashboard` for administrators:
- **Live Logs**: Real-time agent activity stream via WebSockets.
- **Metrics**: Track latency, token usage, and estimated costs in USD.
- **Analytics**: 7-day performance charts (Tokens vs Cost).

---

## 🛡️ Security & Performance

- **Token Optimization**: Hybrid classification saves up to 30% on greeting/simple queries.
- **Data Privacy**: Local vector database and local SQLite for history.
- **Safe Evaluation**: Tools like the calculator use `simpleeval` to prevent code injection.

---

## 📝 License
Internal Use — BeexxAI Enterprise Solution v1.0.0
