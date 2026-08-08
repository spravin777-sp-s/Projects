# CropTech Console

Realtime AI-powered agricultural operating system for farming. India-focused.

> **Status: Phase 0 — Foundation** (auth, roles, Fast Path onboarding, core farm/field CRUD, DB schema)

Full product architecture & UX spec: [`docs/SPEC.md`](docs/SPEC.md). Repo memory: [`AGENTS.md`](AGENTS.md).

## Stack
- **Frontend:** React (Vite)
- **Backend:** Flask (service-oriented), SQLAlchemy, Flask-Migrate
- **DB:** PostgreSQL (source of truth) + Supabase Realtime. SQLite for local dev.
- **Auth:** JWT (access + refresh)

## Project layout
```
backend/    Flask API + SQLAlchemy models + migrations
frontend/   Vite + React app
docs/       Product spec
```

## Quick start

### Backend
```bash
cd backend
uv sync                    # install deps into .venv
cp .env.example .env       # then edit if needed
uv run flask --app app db upgrade   # create/migrate DB
uv run flask --app app run --port 5000
```
Tests:
```bash
cd backend && uv run pytest -q
```

### Frontend
```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```

## Build phases
Phase-gated, each independently demoable, with a human-approval STOP at each end. See AGENTS.md.
0. Foundation *(current)* · 1. MVP Farmer OS · 2. Intelligence Layer · 3. Ecosystem · 4. India-Specific · 5. Cinematic & Polish · 6. Admin & Scale
