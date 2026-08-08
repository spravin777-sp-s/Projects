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
- Phase 2 — Intelligence Layer: AI Advisor + Daily Brief, Crop Scanner, AI Memory, Closing-the-Loop, global explainability. ✅ COMPLETE
- Phase 3 — Ecosystem: Marketplace, Company Portal, Company Verification, Equipment & Labor Marketplace. ✅ COMPLETE
- Phase 4 — India-Specific Differentiators: Schemes & Insurance, Regional Pest Network, Expert Consultation, Community. ✅ COMPLETE
- Phase 5 — Cinematic & Polish: Weather Globe (3D), public-site cinematic, Gamification, Offline-first hardening.
- Phase 6 — Admin & Scale: full Admin OS, audit logs, analytics, rate-limiting.

Each phase independently demoable.

## Current build state (Phase 4 — COMPLETE)
- **Backend:** Flask + SQLAlchemy + Flask-Migrate (Alembic) + Flask-JWT-Extended + Flask-CORS. SQLite dev (`backend/dev.db`, gitignored), Postgres via `DATABASE_URL`. Tests via pytest (107 passing: 83 Phase 0-3 + 24 Phase 4).
- **Frontend:** Vite + React 18 + React Router 6 + Axios. Dev server port 5173, proxies `/api` → `:5000`. Production build clean (114 modules).
- Models (38 tables): Phase 0-2 (17): `User` (Role enum), `FarmerProfile`, `CompanyProfile`, `Farm`, `Field`, `CropAssignment`, `Task`, `Notification`, `WeatherData`, `WeatherAlert`, `Budget`, `Expense`, `Income`, `AIMemory`, `AIRecommendation`, `OutcomeLog`, `CropScan`. Phase 3 (10): `Product`, `Inventory`, `Order`, `OrderItem`, `ProductReview`, `EquipmentListing`, `EquipmentBooking`, `LaborPost`, `LaborApplication`, `CompanyVerification`. Phase 4 (11): `GovernmentScheme`, `SchemeEnrollment`, `InsurancePolicy`, `InsuranceClaim`, `RegionalPestAlert`, `RegionalPestScan`, `ExpertProfile`, `Consultation`, `CommunityGroup`, `CommunityPost`, `CommunityReply`.
- Routes: `auth`, `onboarding`, `farms`, `tasks`, `notifications`, `weather`, `finance`, `dashboard`, `ai` (brief, recommendations generate/accept/ignore, outcome log, ask, memory list), `scan` (upload/analyze, history, confirm, follow-up), `main` (health — phase `4-india-differentiators`). Phase 3: `company` (profile, verification, products, inventory, orders), `marketplace` (browse w/ filters, detail, place order, my orders, reviews), `equipment_labor` (equipment listings/bookings, labor posts/applications). Phase 4: `schemes` (catalog w/ auto-seed, eligibility matches, eKYC tracking, insurance policies, claims w/ 72h window), `insurance` (alias), `regional_alerts` (contributions opt-in, aggregation, list w/ filters, withdraw), `experts` (directory KVK-first, consultations book/reply/rate, scan escalation), `community` (groups, posts w/ crop/type filters, replies w/ expert-verified pinning, upvotes, moderation).
- Services: `weather_service` (Open-Meteo, 30-min cache, rule-based alerts), `ai_service` (LLM-pluggable via env, rule-based fallback, `generate_brief` with reasoning traces + epistemic types + confidence, `generate_recommendations`, `answer_question`), `memory_service` (scoped retrieval: long_term/seasonal/event/conversation, only relevant slice retrieved), `scanner_service` (rule-based crop scan analysis: health score, issue detection, confidence, recommended action). Phase 3: `company_service` (verification submit/review), `marketplace_service` (product create, order place, stock decrement, reviews), `equipment_labor_service` (equipment list/book/confirm, labor post/apply/accept). Phase 4: `schemes_service` (seed_schemes idempotent, eligibility matching, eKYC/enrollment tracking), `regional_alerts_service` (contribution opt-in, anonymized aggregation by crop+issue+geo, withdraw), `expert_service` (create profile, book consultation w/ fee logic KVK-free, reply, rate → rating_avg/count update), `community_service` (create post/reply, expert-verified detection, upvote toggle, moderate hide).
- Frontend pages: PublicHome, RoleSelect, RegisterFarmer, Login, FarmerOnboarding, FarmerDashboard (AI brief + recommendations panel), FarmsPage, FieldDetail, WeatherCenter, TasksPage, FinancePage, CropsPage, AIAdvisor (Brief/Recommendations/Ask/Memory tabs, Why? explainability, accept/ignore, outcome logging, epistemic badges), CropScanner (upload + history with confirm/follow-up, safety disclaimer). Phase 3: CompanyOnboarding, CompanyPortal (overview/products/orders/verification, Verified Seller badge), Marketplace (browse/orders, filters, product detail, order placement, reviews), EquipmentLabor (equipment/bookings/labor tabs). Phase 4: Schemes (schemes/insurance/claims tabs, eKYC buttons, official portal links, policy creation, claim filing w/ 72h notice), RegionalAlerts (filterable alert list, network-effect messaging, empty state), Experts (directory/consultations tabs, crop filter, KVK-free checkbox, consultation booking, rating), Community (post list w/ filters, new post form, post detail w/ replies + upvote, expert-verified badge).
- Dashboard brief: now uses `ai_service.generate_brief()` — every line has reasoning trace (epistemic_type + confidence + source). `is_ai` flag set true when LLM configured, false for rule-based (clearly labeled).
- Closing the loop: recommendation → accept → task created → outcome logged → AI memory updated (event scope, source=outcome). Verified E2E.
- Global explainability: Why? button on every brief line (dashboard + AI Advisor), every recommendation, every AI answer — reveals reasoning trace.

## Key conventions & gotchas (learned during Phase 0 + 1 + 2 + 3 + 4)
- **JWT identity stored as `str(user.id)`** at token creation. ALWAYS wrap `get_jwt_identity()` with `uid_from_identity()` (in `utils/validators.py`) at the route boundary to convert back to int. Forgetting this breaks all authenticated routes.
- **Role is an enum column** on User, NOT a relationship table.
- **Serialization nesting:** `Farm.to_dict(include_fields=True)` MUST pass `include_crops=True` down to `Field.to_dict`, or `crop_assignments` silently vanish from list/detail responses.
- **Migrations:** the `migrations/` dir must NOT pre-exist (even with just a README) before `flask db init`, or Alembic errors "Directory already exists and is not empty."
- **extensions.py** is separated from `__init__.py` to avoid circular imports (models import `db`).
- Config `SECRET_KEY` and `JWT_SECRET_KEY` default to 32+ bytes to silence Flask-JWT-Extended warnings.
- **SQLite datetime tzinfo:** SQLite strips timezone info from stored datetimes. When comparing a DB-loaded datetime with `datetime.now(timezone.utc)`, always normalize with a `_to_aware()` helper (see `weather_service.py`). This caused a 500 in production that tests missed because in-memory test SQLite returned `cached=None`.
- **Weather API:** Open-Meteo (no key required), `weather_service.get_weather_for_user()` caches 30 min per user, generates rule-based alerts. The `requests` library is the only external dep added.
- **Dashboard endpoint:** `/api/dashboard` aggregates weather, farm stats, tasks, finance, crops, alerts, AI brief (via `ai_service.generate_brief`), and AI recommendations in one call.
- **AI service is LLM-pluggable:** `ai_service.py` checks for env config (API key/model). Without it, falls back to rule-based. Both paths return the same shape: `{lines, reasoning[], is_ai}`. Never expose raw LLM output without epistemic labeling.
- **SQLAlchemy `Query.get()` deprecation:** use `db.session.get(Model, id)` instead of `Model.query.get(id)` to silence warnings.
- **Memory retrieval is scoped:** `memory_service.retrieve_relevant()` filters by scope (long_term/seasonal/event/conversation) and recency — never dump the whole memory table into an LLM prompt.
- **Marketplace verification gate:** companies CANNOT list products until their CompanyVerification is approved by an admin. Unverified companies see a "verification required" block instead of the product form. The `Verified Seller` badge in the marketplace is driven by the verification status.
- **Order stock decrement:** `marketplace_service.place_order()` decrements inventory atomically and rejects orders that exceed available stock. Order status lifecycle: placed, confirmed, shipped, delivered (company advances) or cancelled.
- **Equipment booking GPS gating:** equipment owner GPS/location is hidden from the renter until the booking is confirmed by the owner — privacy by design. `EquipmentBooking` status: requested, confirmed, completed, cancelled.
- **Role enforcement:** farmers are blocked from company routes (product/inventory/order management) and companies are blocked from the farmer marketplace order route. Each route checks `current_user.role`.
- **Scheme seeding is idempotent:** `schemes_service.seed_schemes()` is called inside the `GET /api/schemes/` route before listing. It upserts PM-KISAN/PMFBY by `code` — safe to call repeatedly, never creates duplicates.
- **Scheme eligibility matching:** `has_farm_on_file` is the primary match reason (farmer must have a Farm row). The match endpoint auto-creates a `SchemeEnrollment` row (status=`not_enrolled`, ekyc_status=`pending`) on first access, so PATCH endpoints for eKYC have a row to update.
- **Insurance 72h claim window:** `InsuranceClaim.deadline_at` is set to `created_at + 72h` at creation. The `within_72h_window` property uses `_to_aware()` (same SQLite tzinfo fix as weather) to compare against `datetime.now(timezone.utc)`. This is the PMFBY localized-damage reporting deadline.
- **Regional pest network privacy:** `RegionalPestScan.to_dict()` and `RegionalPestAlert.to_dict()` MUST NOT include `farmer_id` or `owner_id` — only aggregated `affected_farm_count`. The E2E test explicitly checks for absence of these fields.
- **Regional alert aggregation:** `regional_alerts_service.aggregate_regional_alerts()` groups active contributions by crop+issue+geo proximity, counts distinct farms, and creates/updates a `RegionalPestAlert` (status=active). Only scans with `detected_issue != "healthy"` can be contributed.
- **Expert KVK-first ordering:** the expert directory endpoint sorts `is_kvk=True` first, then by `rating_avg` desc. KVK experts have `voice_call_fee=None` and `async_question_fee=None` → consultation fee is 0.0 (free fallback).
- **Expert scan escalation:** consultations accept an optional `scan_id` — the route validates the scan belongs to the requesting farmer. This is the "Ask an Expert" path from low-confidence scans.
- **Community expert-verified replies:** only admin role replies are marked `is_expert_verified=True`. The post detail endpoint sorts replies with expert-verified first, and sets `has_expert_verified_reply` on the post.
- **Community create_reply role check:** uses `_require_farmer_or_admin()` (not `_require_farmer_only`) because admin needs to post expert-verified replies. Companies remain blocked.
- **Community upvote toggle:** `POST /api/community/posts/{id}/upvote` toggles — if the farmer already upvoted, it removes the upvote (returns decremented count). No duplicate upvotes per user.
- **Bare form element styling:** Phase 4 CSS explicitly styles `select`, `textarea`, `input` elements that are rendered bare (without wrapper divs) in the new pages. Without this, native browser defaults break the calm/high-contrast dashboard aesthetic.

## Run commands
- Backend: `cd backend && uv run flask --app app db upgrade && uv run flask --app app run --port 5000`
- Frontend: `cd frontend && npm run dev`
- Tests: `cd backend && uv run pytest -q`
- API base: `/api`. All routes prefixed `/api`.

## Key file map
- backend/app/__init__.py — Flask app factory, blueprints registered (auth, onboarding, farms, tasks, notifications, weather, finance, dashboard, ai, scan, main), jwt.user_lookup_loader (str→int), company, marketplace, equipment_labor, schemes, insurance, regional_alerts, experts, community
- backend/app/extensions.py — db, jwt, cors, migrate instances (separated to avoid circular imports)
- backend/app/config.py — config (dev/prod/test)
- backend/app/models/ — user.py, profile.py, farm.py, task.py (Task+Notification), weather.py (WeatherData+WeatherAlert), finance.py (Budget+Expense+Income), ai.py (AIMemory+AIRecommendation+OutcomeLog), scan.py (CropScan), __init__.py (registers all), marketplace.py (Product, Inventory, Order, OrderItem, ProductReview, EquipmentListing, EquipmentBooking, LaborPost, LaborApplication, CompanyVerification), schemes.py (GovernmentScheme, SchemeEnrollment, InsurancePolicy, InsuranceClaim), regional_alerts.py (RegionalPestAlert, RegionalPestScan), experts.py (ExpertProfile, Consultation), community.py (CommunityGroup, CommunityPost, CommunityReply)
- backend/app/routes/ — auth.py, onboarding.py, farms.py, tasks.py, notifications.py, weather.py, finance.py, dashboard.py, ai.py (brief, recommendations, ask, memory), scan.py (upload, history, confirm, follow-up), main.py (phase indicator), company.py, marketplace.py, equipment_labor.py, schemes.py (catalog, matches, eKYC, insurance policies, claims), insurance.py (alias blueprint), regional_alerts.py (contributions, aggregation, list, withdraw), experts.py (directory, consultations, rate), community.py (groups, posts, replies, upvotes, moderation)
- backend/app/services/ — weather_service.py (Open-Meteo), ai_service.py (LLM-pluggable + rule-based fallback), memory_service.py (scoped retrieval), scanner_service.py (rule-based crop scan analysis), company_service.py (verification), marketplace_service.py (products/orders/reviews), equipment_labor_service.py (equipment/labor), schemes_service.py (seed_schemes, eligibility matching), regional_alerts_service.py (contribution, anonymized aggregation), expert_service.py (profiles, consultations, rating), community_service.py (posts/replies, expert-verified, upvotes, moderation)
- backend/app/utils/validators.py — validate_phone, validate_password, uid_from_identity
- backend/tests/ — conftest.py (auth_headers helper), test_auth.py, test_onboarding.py, test_farms.py, test_tasks.py, test_notifications.py, test_weather.py, test_finance.py, test_dashboard.py, test_ai.py, test_scanner.py, test_ecosystem.py (Phase 3: 20 tests), test_phase4.py (Phase 4: 24 tests). E2E: e2e_phase3.py (31 checks), e2e_phase4.py (54 checks).
- backend/migrations/versions/ — phase0 (a454b0c97bed), phase1 (eb17e9deffe8), phase2 (528ce4028959), phase3 (1cc5f83ccb70), phase4 (a0c83981c3b0)
- frontend/src/ — api/ (client.js, endpoints.js — getAIBrief, getAIRecommendations, generateAIRecommendations, acceptRecommendation, ignoreRecommendation, logOutcome, askAI, listAIMemory, uploadScan, listScans, confirmScan, followUpScan, listSchemes, enrollScheme, listInsurance, createPolicy, fileClaim, listRegionalAlerts, listExperts, bookConsultation, community posts/replies/upvotes), context/AuthContext.jsx, pages/farmer/ (FarmerDashboard, FarmsPage, FieldDetail, WeatherCenter, TasksPage, FinancePage, CropsPage, AIAdvisor, CropScanner, Schemes, RegionalAlerts, Experts, Community), components/Layout.jsx (nav includes Scan+AI+Schemes+Alerts+Experts+Community), styles/global.css, pages/onboarding/CompanyOnboarding.jsx, pages/company/CompanyPortal.jsx, pages/farmer/Marketplace.jsx, pages/farmer/EquipmentLabor.jsx, components/CompanyLayout.jsx

## Notes
- Environment: Python 3.13.14, uv 0.12.0. No Postgres/Supabase installed locally; SQLite for dev.
- Do NOT commit secrets, .env, dev.db, node_modules, __pycache__, frontend/dist.
