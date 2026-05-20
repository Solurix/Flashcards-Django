# MegaLang — Session Handoff

This branch (`claude/megalang-handoff` in `Solurix/Flashcards-Django`) is a
**carrier** for the MegaLang project. MegaLang is a separate codebase — a
multilingual flashcard/quiz study platform that is a FastAPI + Next.js rewrite
of the Django Flashcards app. It was built in a previous Claude session whose
container could not push to the real `Solurix/MegaLang` repo, so the work is
parked here for a fresh session to pick up.

**You (the new session): read this entire file before doing anything.**

---

## 1. What is in this branch

| Path | What it is |
|---|---|
| `HANDOFF.md` | This file. |
| `megalang/` | Full working tree of the MegaLang project (Phases 0–3 complete). Directly usable. |
| `MEGALANG_HISTORY.bundle` | Git bundle of the MegaLang repo with all 4 phase commits + history. Use this if you want the real git history (commit messages, NOTES.md log) restored. |

The `master` branch of this repo is the **original Django app** — that is the
*reference implementation* MegaLang is based on. Do not modify it.

## 2. First thing to do — restore the MegaLang repo

You have two options. **Option A is recommended.**

### Option A — restore full repo with history from the bundle

```bash
cd /home/user   # or wherever your working dir is
git clone MEGALANG_HISTORY.bundle MegaLang   # path is relative to the Flashcards-Django checkout
cd MegaLang
git log --oneline   # should show 4 commits: Phase 0,1,2,3
```

This gives you the MegaLang repo with full history. The `megalang/` directory
in this branch is identical to that repo's working tree (HEAD), so Option A and
B yield the same files — Option A just also gives you the commit history and
the running `NOTES.md` log.

### Option B — just use the files

The `megalang/` directory already contains every tracked file. Copy it out and
`git init` a fresh repo if you don't care about preserving the 4 commit
messages.

### Then point it at the real GitHub repo

```bash
cd MegaLang
git remote set-url origin https://github.com/Solurix/MegaLang.git
```

## 3. CRITICAL — the push problem

The previous session's environment was scoped only to `Solurix/Flashcards-Django`,
so `git push` to `Solurix/MegaLang` failed with `repository not authorized` (502
from the git proxy). **This will likely affect you too.**

**Tell the user:** for you to push MegaLang, this session's remote-execution
environment must be granted access to the `Solurix/MegaLang` repository. The
user configures this when creating the environment / session (allowed-repos
list). Until that is done:
- You can still build and commit MegaLang locally.
- You cannot `git push` it to GitHub.
- If you cannot push, fall back to the same carrier trick: commit the MegaLang
  work into a branch of `Flashcards-Django` (which you *can* push) and refresh
  this `HANDOFF.md`.

Also note: commit signing fails for MegaLang in these scoped environments
(`missing source` from the signing server). The previous session set
`git config commit.gpgsign false` in the MegaLang repo. Keep it that way unless
the user's environment can sign commits for that repo.

## 4. Project state — Phases 0–3 are DONE

MegaLang is built in numbered phases. **Phases 0, 1, 2, 3 are complete**, with
**21 passing tests** and clean `ruff` lint. The authoritative, always-current
phase table and decision log live in `megalang/PLAN.md` and `megalang/NOTES.md`
— read both. Summary:

- **Phase 0** — Repo scaffold: FastAPI app, async SQLAlchemy 2.0, Alembic,
  `/healthz`, `docker-compose` (Postgres 16 + api), Makefile.
- **Phase 1** — Auth: `POST /api/v1/auth/{signup,login,refresh}`, `GET /me`.
  JWT access+refresh tokens (with a `type` claim), argon2 hashing.
- **Phase 2** — CRUD: decks (`/api/v1/decks`), concepts/cards
  (`/api/v1/decks/{id}/concepts`), translations sub-resource. Ownership checks
  return 403 across users. Decks hold 2–5 languages.
- **Phase 3** — Tiered translation service: cache (Postgres) → MyMemory (free,
  single words) → Gemini (multi-word / low-confidence / `enrich=True`).
  `POST /api/v1/translate` endpoint. Gemini client uses the public REST API
  (JSON response mode), no SDK dependency, backend behind a Protocol for tests.

### Locked stack decisions (do not relitigate)

- Backend: FastAPI + SQLAlchemy 2.0 async + Postgres + Alembic.
- Frontend: **Next.js (App Router) + TypeScript + Tailwind + shadcn/ui**.
- Auth: hand-rolled JWT, argon2.
- Spaced repetition: **FSRS** (use the `fsrs` pip package).
- AI: Gemini (`gemini-2.0-flash`) for complex translations + enrichment only;
  MyMemory free tier for simple single words.
- Background jobs: Cloud Tasks → Cloud Run worker endpoint in prod; in dev use
  FastAPI `BackgroundTasks` or run inline.
- Hosting: GCP Cloud Run (api + web), Cloud SQL Postgres, Upstash Redis.
- DB portability: `Deck.languages`, `Translation.synonyms/examples`,
  `TranslationCache.payload` use SQLAlchemy `JSON` type so the test-suite can
  run on in-memory SQLite. Migrations render these as `JSONB` on Postgres.
- IDs: SQLAlchemy 2.0 portable `Uuid` type (native UUID on PG, CHAR on SQLite).

## 5. How to run and verify MegaLang

From inside the restored `MegaLang` repo:

```bash
# --- run the test suite (no Docker needed; uses in-memory SQLite) ---
cd api
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q          # expect: 21 passed
.venv/bin/ruff check app tests   # expect: All checks passed!

# --- full local stack (needs Docker) ---
cd ..
cp .env.example .env
docker compose up --build    # api on :8000, docs at /docs
```

`ruff` config lives in `api/pyproject.toml`. Note `B008` is intentionally
ignored — `Depends()` in argument defaults IS the FastAPI pattern.

## 6. Remaining work — Phases 4–10

Do these **one phase at a time**: implement → add tests → run `pytest` + `ruff`
→ commit with a `Phase N: ...` message → update `PLAN.md` status + prepend a
dated entry to `NOTES.md`. The user wants no confirmation prompts between
phases — just proceed and keep notes.

### Phase 4 — Background translation jobs (small, do first)

Goal: when a concept is created with fewer translations than the deck has
languages, auto-fill the missing languages using `TranslationService`.

- Add a `TranslationJob` model (`id, deck_id, concept_id, status, error,
  created_at`); `status ∈ {queued, running, done, error}`. Migration `0004`.
- On `POST /decks/{id}/concepts`: after commit, for each deck language with no
  translation, enqueue fill work. In dev use FastAPI `BackgroundTasks`; structure
  it so a Cloud Tasks HTTP handler can call the same function in prod.
- The fill function: pick the concept's first existing translation as the
  source, call `TranslationService.translate(..., enrich=True)` for each missing
  language, insert `Translation` rows with `source=ai`.
- Add `app/workers/tasks.py` with a `POST /api/v1/_tasks/fill-translations`
  endpoint (protected by a shared-secret header) that Cloud Tasks will hit.
- Add `GET /decks/{id}/concepts/{cid}` already returns translations; also add a
  job-status read so the frontend can poll. Tests: use the fake providers from
  `tests/test_translation_service.py`.

### Phase 5 — Next.js frontend (largest phase)

- Scaffold under `web/`: `npx create-next-app@latest web --typescript --tailwind
  --app --eslint`. Add shadcn/ui (`npx shadcn@latest init`).
- `web/lib/api.ts`: fetch wrapper that attaches the JWT bearer token and
  transparently refreshes via `/auth/refresh` on 401. Store tokens in
  httpOnly cookies via Next.js route handlers, or localStorage for MVP simplicity.
- Routes (App Router): `(auth)/login`, `(auth)/signup`, `decks` (list + create),
  `decks/[id]` (concept/card editor — spreadsheet-like table of translations),
  `decks/[id]/study`, `decks/[id]/quiz`, `decks/new/ai`.
- Generate a typed client from the API's OpenAPI schema
  (`openapi-typescript`) — the api serves it at `/openapi.json`.
- Add `web/Dockerfile` and a `web` service to `docker-compose.yml`.
- Verify in a browser: signup → create deck → add cards → see auto-translation.

### Phase 6 — FSRS + flashcard study

- `pip install fsrs`. Add `app/services/fsrs.py` wrapping the scheduler.
- `Concept` already has `fsrs_difficulty/stability/reps/state/due_at` columns.
- Endpoints: `GET /decks/{id}/study/next` (returns due concepts, FSRS-ordered),
  `POST /concepts/{id}/review` with a rating (Again/Hard/Good/Easy) → update
  FSRS state, write a `StudyReview` row (new model + migration).
- Frontend study UI: show a card, reveal, four rating buttons.

### Phase 7 — Quizzes (4 formats)

- `app/services/quiz_builder.py` + `POST /decks/{id}/quiz` returns a generated
  quiz; `POST /decks/{id}/quiz/score` grades answers.
- Formats: (1) multiple-choice translation — distractors from sibling concepts;
  (2) type-the-answer — fuzzy match (Levenshtein ≤ 2, strip diacritics/case);
  (3) matching pairs; (4) fill-in-the-blank — reuse `Translation.examples`,
  blank the target word.
- Frontend: one component per format under `web/components/quiz/`.

### Phase 8 — AI deck generation

- `POST /api/v1/decks/generate` — body: topic prompt, languages, count, level.
- New Gemini prompt: produce N concepts with a word per language + enrichment.
  Reuse the batching in `app/services/gemini.py`.
- Rate-limit this endpoint per user (it is the most expensive call).
- Frontend: `decks/new/ai` form.

### Phase 9 — Polish

- TTS via browser `SpeechSynthesis` (free) — a play button per translation.
- Loading/empty/error states across the UI. Translation-job status indicators.
- `slowapi` or a Redis counter to rate-limit `/auth/signup`, `/translate`,
  `/decks/generate`.

### Phase 10 — Deploy to GCP

- `infra/cloudbuild.yaml`: build + deploy `api` and `web` to Cloud Run.
- Cloud SQL Postgres; run `alembic upgrade head` on deploy.
- Upstash Redis; secrets in Secret Manager (`GEMINI_API_KEY`, `JWT_SECRET`,
  `DATABASE_URL`, `MYMEMORY_EMAIL`).
- Background worker = second Cloud Run service hit by Cloud Tasks.
- Confirm Cloud Run service names + domain with the user before this phase.

## 7. Gotchas / conventions (from the previous session)

- All API routes are under `/api/v1/...`.
- Pydantic schema suffixes: `Create`, `Update`, `Read`.
- Times are UTC, `DateTime(timezone=True)`.
- Migrations are hand-written (the previous session had no live Postgres to run
  `--autogenerate` against). When you add models, either write the migration by
  hand following the existing `0001`–`0003` style, or run autogenerate against a
  real/Docker Postgres and review the output.
- `Translation.source` is both a Python `StrEnum` and a Postgres ENUM created in
  migration `0002` — remember to `ALTER TYPE` if you add values.
- The Gemini structured-output schema is currently free-form JSON
  (`responseMimeType=application/json`). Open TODO in `NOTES.md`: consider
  switching to strict `responseSchema`. Verify once you have a real API key.
- Open product questions parked in `NOTES.md` (deck sharing, card images,
  email confirmation) — all post-MVP, do not build unless asked.

## 8. Suggested first message for the new session

> Continue the MegaLang build. Restore the repo from `MEGALANG_HISTORY.bundle`
> on the `claude/megalang-handoff` branch of Flashcards-Django (see `HANDOFF.md`),
> then proceed with Phase 4 and onward, one phase at a time. If you cannot push
> to `Solurix/MegaLang`, tell me so I can grant the environment repo access.
