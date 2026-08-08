# CropTech Console — Repository Memory

Persistent context for OpenHands agents working on this repo. Update as the codebase evolves.

## What this product is
CropTech Console is a realtime AI-powered agricultural OS connecting Farmers, Farms, Crops, Weather, Soil, AI, Markets, Agriculture Companies, Machinery, Inputs, and Administration. NOT a website — a digital operating system for farming. India-focused (PM-KISAN, PMFBY, KVK, UPI, SMS/WhatsApp channels).

Authoritative spec: `docs/SPEC.md` (v2, 16 lettered parts, 71 sections). When in doubt, defer to it.

## Architecture (target)
- Frontend: React (Vite), React Three Fiber (Weather Globe, Phase 5), Framer Motion/GSAP for cinematic transitions
- Backend: Flask, service-oriented (Auth, Farmer, Farm, Crop, Planning, Weather, Scanner, AI, Memory, Finance, Marketplace, Company, Notification, Report, Admin, Community, Schemes, Equipment/Labor, Expert Consultation, Offline Sync)
- DB: PostgreSQL source of truth + Supabase Realtime. Local dev uses SQLite (migrations must stay Postgres-compatible).
- Events: WeatherUpdate, CropHealthAlert, TaskCreated/Completed, NotificationCreated, MarketplaceUpdate, OrderUpdate, AIRecommendation, RecommendationOutcomeLogged, EquipmentBookingCreated, LaborPostCreated, CommunityPostCreated, SchemeMatchFound, ExpertConsultBooked, RegionalPestAlertTriggered, etc.
- Offline-first: PWA service-worker caching, local action queue, SMS/USSD fallback for CRITICAL only, compressed resumable uploads, Lite mode toggle.

## Roles
- Farmer, Agriculture Company, Admin. Admin accounts are NEVER publicly selectable. Role-based access control + row-level authorization throughout. Farmer data is NEVER visible to another farmer (Regional Pest Network exposes only aggregated/anonymized data).

## Onboarding (Fast Path — 3 steps, <2 min)
1. Account: name, phone, password, preferred language
2. Location: GPS (optional) or drop pin, approximate OK
3. Current crop: one crop from short list or "Not sure yet"
Then land directly on dashboard. Everything else (Farm, Land, Soil, Water, Finance, Labor, Machinery, Preferences) = on-demand progressive checklist with completion %, triggered contextually, always skippable.

## Cross-cutting product rules (do NOT violate)
- **Global explainability**: every AI number (health %, profit projection, yield estimate, risk score, rotation confidence) is tappable → short reasoning trace. Product-wide, not AI-Advisor-only.
- **Closing the loop**: recommendation → accept/modify/ignore → task → completed/missed → outcome observed → logged against original recommendation → AI memory updated.
- **Crop Lifecycle** loops: Planning→...→Sale→Season Review→back to Planning (no dead-end at Sale).
- **AI Safety epistemics**: distinguish FACT / ESTIMATE / PREDICTION / RECOMMENDATION / WARNING. Speculative never looks certain. Scans = screening, NOT diagnosis. Schemes/insurance = guidance not legal/financial advice; always deep-link official portal.
- **Profit by field AND by crop**, not just farm-wide. Projections labeled as estimates with best/expected/risk cases.
- **Cinematic lives on marketing site + onboarding hero**; in-dashboard stays calm/high-contrast for 6am legibility. Weather Globe is progressive enhancement; 2D map is default fallback for low-end/offline.

## Build phases (phase-gated, human-approval STOP at each end)
- Phase 0 — Foundation: auth, roles, Fast Path onboarding, core farm/field CRUD, PostgreSQL schema for core entities. ← CURRENT
- Phase 1 — MVP Farmer OS: Master Dashboard (real data, no AI yet), Weather Center (2D map), Crop Management, Task Center, Notification Center, basic Finance.
- Phase 2 — Intelligence Layer: AI Advisor + Daily Brief, Crop Scanner, AI Memory, Closing-the-Loop, global explainability.
- Phase 3 — Ecosystem: Marketplace, Company Portal, Company Verification, Equipment & Labor Marketplace.
- Phase 4 — India-Specific Differentiators: Schemes & Insurance, Regional Pest Network, Expert Consultation, Community.
- Phase 5 — Cinematic & Polish: Weather Globe (3D), public-site cinematic, Gamification, Offline-first hardening.
- Phase 6 — Admin & Scale: full Admin OS, audit logs, analytics, rate-limiting.

Each phase independently demoable.

## Current build conventions (Phase 0)
- Backend: Flask + SQLAlchemy + Flask-Migrate + Flask-CORS. SQLite dev (`backend/dev.db`), Postgres via `DATABASE_URL`. Tests via pytest.
- Run backend: `cd backend && uv run flask --app app run --port 5000` (or `uv run python -m app`).
- Run tests: `cd backend && uv run pytest -q`.
- Frontend: Vite + React + react-router-dom + axios. Dev server port 5173.
- Run frontend: `cd frontend && npm run dev`.
- API base: `/api`. All routes prefixed `/api`.
- Auth: Flask-JWT-Extended access tokens (short-lived) + refresh tokens. Passwords hashed (Werkzeug/argon2).
- Migrations: Flask-Migrate (Alembic). Create DB: `uv run flask --app app db upgrade`.

## Key file map
- backend/app/__init__.py — Flask app factory, extensions registered
- backend/app/config.py — config (dev/prod/test)
- backend/app/models/ — SQLAlchemy models
- backend/app/routes/ — API blueprints
- backend/app/services/ — business logic
- frontend/src/ — React app

## Notes
- Environment: Python 3.13, Node 22, uv 0.12. No Postgres/Supabase installed locally yet; SQLite for dev.
- Do NOT commit secrets, .env, dev.db, node_modules, __pycache__.
