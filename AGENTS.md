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
- Phase 0 — Foundation: auth, roles, Fast Path onboarding, core farm/field CRUD, PostgreSQL schema for core entities. ✅ COMPLETE
- Phase 1 — MVP Farmer OS: Master Dashboard (real data, no AI yet), Weather Center (2D map), Crop Management, Task Center, Notification Center, basic Finance. ✅ COMPLETE
- Phase 2 — Intelligence Layer: AI Advisor + Daily Brief, Crop Scanner, AI Memory, Closing-the-Loop, global explainability. ← NEXT
- Phase 3 — Ecosystem: Marketplace, Company Portal, Company Verification, Equipment & Labor Marketplace.
- Phase 4 — India-Specific Differentiators: Schemes & Insurance, Regional Pest Network, Expert Consultation, Community.
- Phase 5 — Cinematic & Polish: Weather Globe (3D), public-site cinematic, Gamification, Offline-first hardening.
- Phase 6 — Admin & Scale: full Admin OS, audit logs, analytics, rate-limiting.

Each phase independently demoable.

## Current build state (Phase 1 — COMPLETE, commit 662115e)
- **Backend:** Flask + SQLAlchemy + Flask-Migrate (Alembic) + Flask-JWT-Extended + Flask-CORS. SQLite dev (`backend/dev.db`, gitignored), Postgres via `DATABASE_URL`. Tests via pytest (38 passing).
- **Frontend:** Vite + React 18 + React Router 6 + Axios. Dev server port 5173, proxies `/api` → `:5000`.
- Models: `User` (Role enum), `FarmerProfile`, `CompanyProfile`, `Farm`, `Field`, `CropAssignment`, `Task`, `Notification`, `WeatherData`, `WeatherAlert`, `Budget`, `Expense`, `Income`.
- Routes: `auth`, `onboarding`, `farms`, `tasks` (CRUD + complete), `notifications` (list/read/mark-all), `weather` (current/alerts/map), `finance` (budget/expenses/income/summary), `dashboard` (aggregation endpoint), `main` (health).
- Weather Service: Open-Meteo API (no key needed), 30-min cache, rule-based alerts (heavy rain, high temp, frost, wind).
- Frontend pages: PublicHome, RoleSelect, RegisterFarmer, Login, FarmerOnboarding, FarmerDashboard (live data), FarmsPage, FieldDetail, WeatherCenter (7-day+24h forecast), TasksPage (CRUD+filter), FinancePage (budget+expenses+income), CropsPage.
- Dashboard brief: rule-based contextual summary (weather, alerts, crops, tasks, profit). AI Daily Brief = Phase 2.

## Key conventions & gotchas (learned during Phase 0 + 1)
- **JWT identity stored as `str(user.id)`** at token creation. ALWAYS wrap `get_jwt_identity()` with `uid_from_identity()` (in `utils/validators.py`) at the route boundary to convert back to int. Forgetting this breaks all authenticated routes.
- **Role is an enum column** on User, NOT a relationship table.
- **Serialization nesting:** `Farm.to_dict(include_fields=True)` MUST pass `include_crops=True` down to `Field.to_dict`, or `crop_assignments` silently vanish from list/detail responses.
- **Migrations:** the `migrations/` dir must NOT pre-exist (even with just a README) before `flask db init`, or Alembic errors "Directory already exists and is not empty."
- **extensions.py** is separated from `__init__.py` to avoid circular imports (models import `db`).
- Config `SECRET_KEY` and `JWT_SECRET_KEY` default to 32+ bytes to silence Flask-JWT-Extended warnings.
- **SQLite datetime tzinfo:** SQLite strips timezone info from stored datetimes. When comparing a DB-loaded datetime with `datetime.now(timezone.utc)`, always normalize with a `_to_aware()` helper (see `weather_service.py`). This caused a 500 in production that tests missed because in-memory test SQLite returned `cached=None`.
- **Weather API:** Open-Meteo (no key required), `weather_service.get_weather_for_user()` caches 30 min per user, generates rule-based alerts. The `requests` library is the only external dep added.
- **Dashboard endpoint:** `/api/dashboard` aggregates weather, farm stats, tasks, finance, crops, alerts, and a rule-based brief in one call. The brief is clearly labeled `is_ai: false` until Phase 2.

## Run commands
- Backend: `cd backend && uv run flask --app app db upgrade && uv run flask --app app run --port 5000`
- Frontend: `cd frontend && npm run dev`
- Tests: `cd backend && uv run pytest -q`
- API base: `/api`. All routes prefixed `/api`.

## Key file map
- backend/app/__init__.py — Flask app factory, blueprints registered, jwt.user_lookup_loader (str→int)
- backend/app/extensions.py — db, jwt, cors, migrate instances (separated to avoid circular imports)
- backend/app/config.py — config (dev/prod/test)
- backend/app/models/ — user.py, profile.py, farm.py, task.py (Task+Notification), weather.py (WeatherData+WeatherAlert), finance.py (Budget+Expense+Income), __init__.py (registers all)
- backend/app/routes/ — auth.py, onboarding.py, farms.py, tasks.py, notifications.py, weather.py, finance.py, dashboard.py, main.py
- backend/app/services/weather_service.py — Open-Meteo integration, 30-min cache, rule-based alert generation
- backend/app/utils/validators.py — validate_phone, validate_password, uid_from_identity
- backend/tests/ — conftest.py (auth_headers helper), test_auth.py, test_onboarding.py, test_farms.py, test_tasks.py, test_notifications.py, test_weather.py, test_finance.py, test_dashboard.py
- frontend/src/ — api/ (client.js, endpoints.js), context/AuthContext.jsx, pages/farmer/ (FarmerDashboard, FarmsPage, FieldDetail, WeatherCenter, TasksPage, FinancePage, CropsPage), components/Layout.jsx, styles/global.css

## Notes
- Environment: Python 3.13.14, uv 0.12.0. No Postgres/Supabase installed locally; SQLite for dev.
- Do NOT commit secrets, .env, dev.db, node_modules, __pycache__, frontend/dist.
