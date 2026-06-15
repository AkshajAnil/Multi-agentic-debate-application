# Multi-Agent Debate System

Local full-stack scaffold for a RAG-grounded debate system with:

- FastAPI backend
- Next.js frontend
- Login, home/session, and debate endpoints
- Three-agent debate flow: Pro, Con, Judge
- Service boundaries for Redis, Tavily, Pinecone, PostgreSQL, and LangSmith

## Structure

```text
backend/
  app/
    main.py
    config.py
    schemas.py
    auth.py
    graph.py
    agents/
    services/
frontend/
  app/
    page.tsx
    login/page.tsx
    debate/page.tsx
  lib/api.ts
```

## Backend Setup

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open:

```text
http://localhost:3000
```

## Run Everything Locally

From the project root:

```powershell
python .\start.py
```

If `python` is not available on PATH, use the bundled backend venv Python:

```powershell
.\backend\.venv\Scripts\python.exe .\start_local.py
```

Or with PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\start-local.ps1
```

This starts the FastAPI backend on port `8000` and the Next.js frontend on port `3000`.

## Environment

Copy `.env.example` to `.env` inside `backend/` and fill the keys you want to enable.

The current scaffold runs with mock debate agents if external API keys are missing.
"# Multi-agentic-debate-application" 
