# Finder — Full Architecture Review (Read-Only Audit)

Audit date: 2026-07-17. No files were modified. Every issue below was verified against the actual source before being reported.

---

## 1. Project Summary

Finder is a lost-and-found platform for Bangladesh (bilingual English/Bangla) consisting of:

- A **Flutter app** (`lib/`, 38 files, Riverpod + Dio + supabase_flutter) where users sign up, report lost/found **people** and **documents** with photos, browse a feed, get AI match notifications, and chat with the other party.
- A **FastAPI backend** (`backend/app`, 119 files) that owns report CRUD, image upload to Supabase Storage, AI processing (face embeddings, description embeddings, OCR), a weighted matching engine, notifications, and chat.
- **Supabase** as auth (GoTrue JWT), Postgres (with pgvector), Storage, and Realtime (chat + notification live updates).

Intended flow: user authenticates directly with Supabase Auth → Flutter calls FastAPI with the Supabase JWT → backend verifies the token, stores the report + face embedding in `posts`, uploads the image to the `finder-images` bucket → a background task scores candidates (50% face + 20% description + 15% location + 10% age + 5% gender) → matches are upserted to `person_matches`/`document_matches` → an event bus triggers notifications → the user opens the notification, views the match, confirms it, and starts a realtime chat.

**Key finding up front:** the repository contains **two complete, incompatible backends** (a legacy monolith at `backend/main.py` and the structured app at `backend/app/`), and in the structured (live) backend the AI face/description engines are **unimplemented stubs**, so the core "AI matching" value proposition does not actually function. Several integration seams (backend↔DB schema, backend↔Flutter contracts) are broken.

## 2. Architecture Overview

### Live backend (`backend/app`, started via `run.py` / Dockerfile → `uvicorn app.main:app`)
- `app/main.py` — lifespan (init Supabase client, preload EasyOCR, register `match_created` event listener), middleware stack (Auth → Logging → ErrorHandler → CORS), routers under `/api/v1` plus a duplicate OCR mount at `/api/ocr`.
- API layer: `app/api/{auth, lost, found, document_post, document, match, notification, health}.py` + `app/routers/chat.py`.
- Service layer: `PostService`, `MatchService`, `NotificationService`, `ChatService`, `OCRService`, `StorageService`, `DocumentService`.
- Repository layer: `LostRepository`/`FoundRepository` (both on the shared `posts` table), `DocumentRepository`, `MatchRepository`, `NotificationRepository`, `ChatRepository`, `ProfileRepository`.
- AI layer: `matching_engine.py` (real, Sentence-Transformers), `ocr_engine.py`+`ocr_service.py` (real, EasyOCR), `face_engine.py` (**stub, returns zero vector**), `description_engine.py` (**stub, returns zero vector**), `model_loader.py` (loads OCR only).
- Cross-cutting: `core/security.py` (JWT verified by calling Supabase GoTrue per request), `core/events.py` (in-process event bus), `core/job_manager.py` (dedup lock), `core/exception_handlers.py`.

### Legacy backend (dead code, still in repo)
`backend/main.py` + `supabase_config.py` + `ai_processor.py` — a v3 monolith with its own endpoints (`/analyze-post`, `/search-face`, `/my-matches`, `/enable-chat/...`), its own match tables (`post_matches`, `doc_id_1`-style `document_matches`), DeepFace/BNLP processing, and pgvector `match_faces` RPC. **It cannot start** (see Critical #1).

### Flutter
- Feature-first layout (`features/auth|post|feed|chat|search`), Riverpod providers, one shared `DioClient` singleton that injects the Supabase access token.
- Auth, search, profile, and user-post screens talk **directly to Supabase**; feed, report creation, notifications, matches, OCR, and chat go through the **FastAPI backend**; chat/notification live updates come from **Supabase Realtime** directly. Three data paths coexist by design, but with no single source of truth.

### Database (from `FINAL_SETUP.sql`, `FINAL_SETUP_CHAT.sql`, `migrations/`)
`users`, `posts` (shared lost+found, `face_embedding vector(512)`), `documents`, `person_matches`, `post_matches` (legacy), `document_matches` (legacy-shaped), `notifications`, `conversations`, `messages`, `failed_ai_processing`, `pets`/`pet_matches` (unused by any code). RLS enabled throughout; backend uses the service-role key and bypasses RLS.

## 3. Feature Flow (traced end-to-end, with breakpoints marked ⚠)

- **Signup/Login/Logout**: Flutter → Supabase Auth directly (`auth_controller.dart`); profile row inserted into `users` (`id = uid = auth.uid`). Backend `/api/v1/auth/*` endpoints are TODO stubs returning placeholder tokens — dead code, unused by the app. Works.
- **JWT on API calls**: `DioClient` attaches `Bearer <supabase access token>` → `AuthMiddleware` (`middlewares/auth.py`) verifies by calling `supabase.auth.get_user(token)` over the network per request → `request.state.user` → `get_current_user_id`. Works, but adds a network round-trip to every request (Performance).
- **Lost/Found person report**: `report_person_screen` → `post_controller.createPost` (⚠ sends the same free-text `location` as both division and district) → multipart POST `/api/v1/lost/` → `PostService.create_lost_report`: validate → upload to Storage → ⚠ `FaceEngine`/`DescriptionEngine` stubs produce zero vectors; description embedding computed but never persisted → insert into `posts` → background `MatchService.find_matches_for_person`.
- **Matching**: candidates from opposite type filtered by `ilike '%<full location string>%'` (⚠ over-narrow) and `face_embedding is not null` (zero vectors pass) → `MatchingEngine` scores; ⚠ face similarity always 0 (zero vectors), location similarity always 0 (`division`/`district` columns never stored), so score ≈ 20% desc + 10% age + 5% gender, on a 0–100 scale → ⚠ compared against threshold 0.4 meant for a 0–1 scale, so nearly everything passes and nearly everything is labeled "High" confidence → upsert into `person_matches` → `match_created` event.
- **Notification creation**: event listener → `NotificationService.handle_match_created` → dedup upsert into `notifications` with `match_id`/`match_type`/`data`. Works.
- **Notification delivery/list**: Flutter Realtime subscription triggers refetch → GET `/api/v1/notification/` → ⚠ `model_dump()` puts a `datetime` into `JSONResponse` → 500 as soon as a user has ≥1 notification; and the response schema strips `match_id`/`metadata` anyway, so the app can never learn which match a notification refers to.
- **Match details / Connect**: notification tap reads `notification['metadata']['match_id']` (⚠ never present) → GET `/api/v1/match/{id}` (works if called) → `ConnectScreen` (⚠ multiplies the already-0–100 score by 100).
- **Confirm match**: POST `/api/v1/match/confirm/{id}` → `MatchService.confirm_match` → ⚠ `RecordNotFoundException` used without import (NameError → 500 on missing match); happy path updates status.
- **Chat**: `/api/v1/chat/start` validates notification → loads match → ⚠ reads `user_id_1`/`user_id_2`/`lost_user_id`/`found_user_id`, none of which exist in `person_matches` → 403 "not a participant" for every person match → chat unreachable through the intended flow. Messaging endpoints + Realtime themselves are correctly built.
- **Document report + OCR**: `report_document_screen` → POST `/api/ocr/extract` (EasyOCR autofill; request/response contracts match; works) → POST `/api/v1/documents/lost|found` → insert into `documents` (⚠ no keyword extraction is ever run, `nlp_keywords` stays empty) → background document matching → ⚠ upsert uses columns `lost_document_id`/`found_document_id` that don't exist in `document_matches` (`doc_id_1`/`doc_id_2` schema) → insert fails → document matching dead.
- **Feed**: 4 parallel GETs (lost/found × person/document) → merged client-side → ⚠ `post_controller.dart:97-103` rewrites `type` from `status` ('published' → 'lost'), so found items display as "lost"; ⚠ soft-deleted posts still appear (`get_all` has no `deleted_at` filter).
- **Search**: Flutter queries `posts`/`documents` directly via Supabase (bypasses backend). Works via RLS public-read.
- **Profile**: read/update directly via Supabase; avatar via `SupabaseStorageService`. Works.

## 4. Module Responsibilities

| Module | Responsibility | State |
|---|---|---|
| `app/main.py`, `run.py` | live entrypoint | Working |
| `app/api/lost.py`, `found.py` | person report HTTP + DI wiring | Working, no ownership checks |
| `app/api/document_post.py`, `document.py` | document CRUD + OCR endpoint | Working (no NLP on create) |
| `app/api/match.py`, `notification.py` | match review, notification HTTP | Bugs (serialization, import) |
| `app/routers/chat.py` + `chat_service/repository` | chat | Solid, but unreachable (start_chat 403) |
| `app/services/post_service.py` | report orchestration | Well-structured, feeds on stub AI |
| `app/services/match_service.py` | matching orchestration | Scale bug, schema mismatch |
| `app/services/notification_service.py` | notifications + event handler | Working |
| `app/ai/matching_engine.py` | scoring math | Real, well-documented, returns 0–100 |
| `app/ai/ocr_engine.py`, `ocr_service.py` | OCR pipeline | Real, the best-built AI part |
| `app/ai/face_engine.py`, `description_engine.py` | embeddings | **Stubs (zero vectors)** |
| `app/services/storage_service.py` | Supabase Storage | Working (str-subclass hack) |
| Legacy: `backend/main.py`, `ai_processor.py`, `supabase_config.py` | old monolith | Dead, cannot start |
| Dead scaffolding: `app/routers/{posts,documents,matches,notifications,health}.py`, `app/api/router.py`, `app/api/{auth,profile,health-partial}`, `app/dependencies.py`, `app/middleware/auth.py`, `app/middlewares/{logging,rate_limit}.py`, `app/{background,jobs,cache,database}/`, `app/models/*`, most of `app/tests/` | placeholders/duplicates | Unused |

## 5. Dependency Map

- Routers → `dependencies/deps.py` (`get_supabase`, `get_current_user_id`) → `core/database.get_db()` → **new Supabase client per request**.
- Routers construct their own service graphs inline (`get_post_service` builds 7 objects per request, incl. `SupabaseService.__new__` bypass and `StorageService()` which creates *another* client).
- `MatchService` → repositories (via ad-hoc `_Wrapper`) + `matching_engine` singleton + `job_manager` + `event_bus` → `NotificationService.handle_match_created` (listener registered in lifespan with its own third client).
- `AuthMiddleware` → `core/security.decode_supabase_jwt` → GoTrue network call + another fresh client.
- Config chain: `app/config.py` ← re-exported by `core/settings.py` ← re-exported by `core/config.py` (three names, one Settings).
- Flutter: screens → Riverpod providers → repositories → `DioClient` (backend) or `Supabase.instance` (direct) — clean and consistent on the client side.

## 6. Code Quality Review

**Strengths**
- The structured backend has a real layered design (API → Service → Repository → Supabase) that is mostly respected in the live code path; OCR pipeline and matching-engine math are genuinely well engineered and documented; consistent error envelopes; JWT verification refuses to fall back to unsigned decode; RLS policies are thoughtful; Flutter state management (Riverpod + Realtime with reconnect/backoff, optimistic chat sends) is above average for a final-year project.

**Weaknesses**
- Massive duplication: two backends, two router trees, two middleware packages, two dependency modules, three config modules, two DB-client modules, four match tables across two generations. Nothing was deleted when the architecture was rewritten, and the halves were never integration-tested together — every cross-layer seam (service↔schema, API↔Flutter) has a mismatch.
- The AI core that the product depends on was never implemented in the live backend (stubs), while the fully implemented legacy AI (`ai_processor.py`) is unreachable.
- No meaningful tests (placeholders asserting nothing); virtualenvs (`backend/venv311`, `.venv`) and `build/` committed inside the project (~100k files of noise); requirements unpinned.

## 7. Identified Issues (all verified)

### Critical
1. **Live face/description AI is a stub — matching is fake.** `app/ai/face_engine.py:15-20` and `description_engine.py:16-21` return `np.zeros(...)`. Every `posts.face_embedding` is a zero vector; `matching_engine.calculate_face_similarity` guards zero vectors → face score always 0. The 50%-weight face component and 15% location component (division/district never stored — `PostService` writes only combined `location`) are permanently 0. Affects: entire matching flow.
2. **Score-scale mismatch corrupts all match records.** `matching_engine` returns `final_score` in 0–100; `match_service.py:111-131` filters with `PERSON_MATCH_THRESHOLD=0.4` (0–1 scale) and labels confidence with `> 0.8`/`> 0.6` — so virtually any candidate becomes a "High confidence" match; `similarity_score` stored as 0–100 for persons but 0–1 for documents; Flutter (`connect_screen.dart:28`, `notification_screen.dart:154`) multiplies by 100 again → "6,500% match" class of output, mass low-quality match records and notification spam.
3. **Document matching writes to non-existent columns.** `match_service._run_document_match` upserts `{lost_document_id, found_document_id, confidence_level, matched_fields, updated_at}` with `on_conflict="lost_document_id,found_document_id"`, but `document_matches` (FINAL_SETUP.sql:447-458) has `doc_id_1/doc_id_2/user_id_1/user_id_2/match_score/nlp_similarity`. Every document-match insert fails. Additionally `documents.nlp_keywords` is never populated (no NLP step in `document_post.py`), so scores would be 0 anyway.
4. **Chat is unreachable for person matches.** `chat_service.start_chat:115-122` derives participants from `user_id_1/user_id_2/lost_user_id/found_user_id`; `person_matches` has none of these columns → both `None` → 403 for every legitimate user. The whole match→chat funnel is broken at the last step.
5. **Notification list endpoint 500s and strips match data.** (a) `api/notification.py:114` passes `model_dump()` (containing `datetime`) into `JSONResponse` → `TypeError: Object of type datetime is not JSON serializable` → HTTP 500 whenever a user has ≥1 notification. (b) `NotificationResponse` (schemas/notification.py) omits `match_id`, `match_type`, `data`; Flutter (`notification_screen.dart:123-124, 236`) reads `notification['metadata']['match_id']` and `notification['type']` → even if (a) were fixed, match navigation can never trigger. Affects: notification → match → connect → chat, i.e. the product's main loop.
6. **No ownership checks on person-report update/delete (IDOR).** `api/lost.py` / `found.py` `PUT`/`DELETE /{report_id}` and `PostService.update_/delete_*` never compare the report's `authorId` to the authenticated user; the backend uses the service-role key (RLS bypassed) → any logged-in user can modify or soft-delete anyone's report. (Documents DO check: `document_post.py:197-202`.)
7. **Legacy backend `backend/main.py` cannot start.** Lines 64-66 use `AuthMiddleware`, `RequestLoggingMiddleware`, `ErrorHandlerMiddleware` with no import → `NameError` at import time. Definite bug; harmless only because the Dockerfile runs the other backend — but the file's presence (plus `supabase_config.py`, `ai_processor.py`, `main_simple` pycache) makes the deploy target ambiguous.

### High
8. **Report updates that change the description always fail.** `post_service.update_lost_report:304-307` (and found twin) write `payload["description_embedding"]`, a column that exists in **no** SQL file → PostgREST error → `RepositoryError`. Every description edit 500s.
9. **Missing import crashes match confirmation on stale IDs.** `match_service.py:389` raises `RecordNotFoundException` which is never imported in the module → `NameError` → 500 instead of 404.
10. **Feed mislabels every item as "lost".** `post_controller.dart:97-103` overwrites `post['type']` from `status`; live rows have `status='published'` → label becomes 'lost' for all posts and documents, including found ones.
11. **Soft-deleted reports still appear in the feed.** `LostRepository.get_all` / `FoundRepository.get_all` filter neither `deleted_at` nor `status` (`lost_repository.py:124-138`), while `soft_delete` only sets those fields.
12. **`final_score` is never written.** `MatchRepository` sorts/filters on `final_score` (`get_person_matches`, `get_top_matches`) but `match_service` stores the value in `similarity_score` only → `final_score` stays 0.0; ranking queries are meaningless.
13. **Per-request client/auth overhead.** Every request: 1 GoTrue HTTP call (`security.py:27-28` via yet another fresh client) + ≥1 `create_client` in `get_db()` + more in `SupabaseService()`/`StorageService()` constructors. Significant latency and connection churn under load.
14. **Event-loop blocking AI.** Sentence-Transformer `encode()` runs synchronously per candidate inside the async matching task (up to `MATCHING_MAX_CANDIDATES=100` encodes); blocks the single event loop; `asyncio.wait_for` timeout cannot preempt CPU-bound work. First match request also pays the full model download/load.
15. **Candidate pre-filter is over-restrictive.** `get_matching_candidates` requires `location ilike '%<full "Division, District" string>%'` — any wording difference excludes a candidate entirely, silently shrinking recall to near-exact location strings.

### Medium
16. `app/run.py` is broken (`from app.main import create_app` — no such function) — second dead entry point alongside the working root `run.py`.
17. Duplicate/contradictory scaffolding: `app/routers/*` vs `app/api/*`; `app/api/router.py` vs `api.py`; `app/middleware/` vs `app/middlewares/` (live code takes logging+error from one and auth from the other; each also contains an unused twin); `app/dependencies.py` shadowed by the `app/dependencies/` package; `config.py`→`core/settings.py`→`core/config.py` re-export chain; `core/database.py` vs `database/connection.py`; `app/{background,jobs,cache}` all TODO stubs. High cognitive load, easy to edit the dead twin.
18. `/api/v1/auth/*` endpoints return hard-coded placeholder tokens (`api/auth.py`) — dead but dangerous-looking; also unreachable in practice (not in `PUBLIC_PATHS`, so they demand a token to log in).
19. `FinderException` handler maps every domain error to HTTP 500 (`exception_handlers.py:28` — `FinderException` has no `status_code` attr), so user mistakes (validation, not-found) surface as server errors; `get_supabase`'s `DatabaseConnectionException("Database")` yields 500 instead of 503.
20. DI hacks: `SupabaseService.__new__(SupabaseService)` (api/lost.py:56, document_post.py:34), duplicated `_Wrapper` classes; `get_notification_service` ignores the injected `db` and builds a fresh client per request; `UploadResult` str/dict hybrid subclass.
21. OCR router double-mounted (`/api/v1/document/extract` and `/api/ocr/extract`); deprecated `/parse` retained.
22. Flutter dead/duplicated code: `MatchDetailScreen` never navigated to (built for the legacy notification payload), duplicate `matchRepoProvider` in two files, dummy `documentsProvider`; `match_repository.dart` contains leftover AI-conversation comments ("Wait, confirmMatch uses…").
23. Mixed data-access: search/profile bypass the backend and read Supabase directly while feed goes through the API — two contracts to keep in sync (e.g. search shows soft-deleted posts too? — it does filter `deleted_at` only in the repos, Flutter search does not filter `deleted_at`/`status` at all).
24. `notifications` "soft delete" physically deletes (`notification_repository.soft_delete` comment admits it); name misleads callers.
25. Tests are empty placeholders (`app/tests/*` 9-24 lines); no integration tests — which is precisely why issues 3-5 shipped.
26. `pets`/`pet_matches`/`post_matches`/`failed_ai_processing` tables and `match_faces` RPC serve only the dead legacy backend.
27. Committed `backend/venv311/` (~65k files incl. torch/tensorflow) and root `.venv/`, plus Flutter `build/` output — repo bloat, secret-leak surface, and the reason any tooling on this folder crawls.

### Low
28. `backend/.env` holds a real service-role key in plaintext in the project folder (no evidence of VCS commit, but it sits next to code that is clearly being shared/reviewed). Flutter bundles root `.env` as an asset (anon key only — acceptable, but `BACKEND_URL` is baked in).
29. Unpinned `requirements.txt`; Dockerfile mounts the whole context (`.:/app`) in compose including venv; Redis service defined but the live code never uses it (`app/cache` is a stub).
30. `datetime.utcnow()` deprecation in legacy code; print-based logging in legacy; emojis in notification titles stored in DB; `age` stored as text; misc TODOs (73 across 50 files).
31. `AuthMiddleware.PUBLIC_PATHS` omits `/api/v1/health` (health check requires a token unless hit at bare `/health`).

## 8. Project Health Score: **34 / 100**

Breakdown: architecture skeleton and intent (good, +), OCR + chat + Flutter client craftsmanship (+), but the primary feature (AI matching) is non-functional (stubs, scale bug, schema mismatch), the primary user journey (notification → match → chat) is broken at four consecutive steps, there is an IDOR on core resources, an endpoint that 500s under normal use, ~40% of the backend files are dead or duplicated, and there are zero real tests. The system *looks* production-grade at file level and is demo-grade at behavior level.

## 9. Production Readiness: **No**

Blocking reasons: (1) match/notification/chat pipeline broken end-to-end (Critical 1-5); (2) IDOR on report update/delete with a service-role backend (Critical 6); (3) notification list 500 (Critical 5a); (4) no ownership of which backend is canonical while a non-starting legacy one ships in the same image (`COPY . /app`); (5) per-request auth network calls + event-loop-blocking inference will not survive concurrent load; (6) no tests to protect any fix. Chat, OCR, auth, and storage are individually close to production quality, but the product's core loop is not.

## 10. Repair Roadmap (prioritized, no code)

1. **Choose the canonical backend** (the structured `app/`) and quarantine/delete the legacy monolith, dead scaffolding (routers/, middleware-vs-middlewares split, dependencies.py, config re-export chain, background/jobs/cache stubs), plus venvs/build from version control.
2. **Reconcile DB schema with the live code**: `document_matches` columns, missing `description_embedding` (or stop writing it), `posts.division`/`district` (or teach the engine the combined `location`), decide fate of `post_matches`/`pets`.
3. **Implement the real FaceEngine/DescriptionEngine** (port DeepFace/ArcFace + Sentence-BERT from `ai_processor.py` or use `model_loader`), and persist both embeddings on create/update.
4. **Fix the scoring contract**: one scale (0–1 or 0–100) across engine → service → DB → Flutter; correct threshold/confidence comparisons; write `final_score`.
5. **Fix the notification API**: JSON-safe serialization; include `match_id`, `match_type`, `data`; align Flutter field names (`type` vs `notification_type`, `metadata` vs `data`).
6. **Fix chat start**: derive participants from the posts' `authorId`s (or add user columns to `person_matches`); align allowed statuses with the confirm flow.
7. **Add authorization**: ownership checks on person-report update/delete; fix the `RecordNotFoundException` import; map domain exceptions to correct HTTP codes.
8. **Fix feed correctness**: stop rewriting `type` from `status` in Flutter; filter `deleted_at`/`status` in `get_all` and in the direct-Supabase search path.
9. **Performance pass**: cache one Supabase client (or per-request via lifespan), verify JWTs locally (JWKS) instead of a GoTrue call per request, run inference in a thread/process pool, relax the location pre-filter.
10. **Then hardening**: real tests for the five flows above (they would have caught almost everything here), pinned dependencies, rate limiting (the middleware already exists), document-NLP keyword extraction on create, and a single documented entrypoint.
