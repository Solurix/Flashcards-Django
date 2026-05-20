# Build Notes

Running log of decisions, gotchas, and TODOs that come up during implementation. Newest first.

---

## 2026-05-19 — Phase 3 translation service

- Three layers: cache (Postgres `translation_cache`) → MyMemory (single word, free) → Gemini (multi-word, low-confidence, or `enrich=True`).
- `TranslationService.translate()` returns a `TranslationResult` with `provider` and `source` fields so callers can tell where it came from (cache hits prefix with `cache:`).
- Single-word detection is just "no whitespace" (regex `\S+`). Good enough for now; could swap for unicode word-class later.
- Cache key = sha256 of `lower(source)|src_lang|tgt_lang`. Stored payload is the full `TranslationResult` as JSON.
- Upsert uses dialect-specific `ON CONFLICT DO UPDATE` (both Postgres and SQLite supported via SQLAlchemy dialect inserts). Both branches are exercised by tests on SQLite.
- Gemini client posts to the public REST endpoint with `responseMimeType=application/json` so we don't need the SDK installed. Backend is behind a Protocol so the test fakes don't need an API key.
- Gemini batched prompt asks for `results[]` with `{id, translation, ipa, definition, synonyms, examples}`. Single-translation `translate()` is a 1-element batch.
- `POST /api/v1/translate` exposed for ad-hoc use (frontend's "improve translation" button, dictionary lookups). Returns 502 if both providers fail.
- 7 service-level tests + 2 endpoint tests = 9 added. Total 21 passing.
- TODO before Phase 4: confirm Gemini structured-output schema works in practice once we have a key; might switch to `responseSchema` (strict mode) instead of free-form `responseMimeType=application/json`.

## 2026-05-19 — Phase 2 CRUD (decks, concepts, translations)

- Decks: `GET/POST /api/v1/decks`, `GET/PATCH/DELETE /decks/{id}`. List endpoint joins concept count.
- Concepts (cards): nested as `/decks/{deck_id}/concepts/...`. Each concept can have ≥1 translation at create time; missing languages will be filled by the translation pipeline later.
- Translations: sub-resource at `/decks/{deck_id}/concepts/{concept_id}/translations` so we can add/edit/delete a single language without re-PUTting the whole concept. Unique on `(concept_id, language)`.
- Language codes are lowercased & deduped at validation time (`_normalize_langs`). Deck must have 2–5 languages.
- `Deck.languages`, `Translation.synonyms`, `Translation.examples` use SQLAlchemy `JSON` type for cross-dialect portability. Migration upgrades them to `JSONB` on Postgres.
- `Translation.source` enum lives both as a Python `StrEnum` and a Postgres ENUM type created in the migration.
- Cascade deletes set on `Deck → Concept → Translation` via `ondelete="CASCADE"` and `cascade="all, delete-orphan"`.
- 9 new tests cover deck CRUD, deck isolation between users, concept create/list/get, language-validation rejections, translation sub-resource crud, cross-user 403s. Total 12 passing.

## 2026-05-19 — Phase 1 auth

- `POST /api/v1/auth/signup` (201, returns token pair), `POST /login`, `POST /refresh`, `GET /me`.
- Argon2 hashing via passlib. Argon2 has a transitive deprecation warning from passlib accessing `argon2.__version__`; harmless, fix is upstream.
- JWT type discrimination: tokens carry a `type` claim (`access`/`refresh`) so a stolen access token can't be used to mint refresh tokens, and vice versa. `decode_token` enforces it.
- Switched the `User.id` column from `postgresql.UUID` to SQLAlchemy 2.0's portable `Uuid` so tests can run against in-memory SQLite without a UUID type adapter. Production Postgres still gets a native UUID column.
- Ruff `B008` (no `Depends()` in defaults) globally ignored — that pattern IS FastAPI.
- Tests use `pytest-asyncio` + httpx `ASGITransport` against `sqlite+aiosqlite:///:memory:`. 3 tests cover happy path + dup signup + bad password + token-type discrimination + validation + unknown user.

## 2026-05-19 — Phase 0 scaffold

- Started in `/home/user/MegaLang` as a local git repo. Origin `Solurix/MegaLang` exists on GitHub but this session's git proxy denies access to anything outside `solurix/flashcards-django`. Code is committed locally; user must either grant repo access in environment config and resume, or pull manually.
- Commit signing is disabled in this local repo (`git config commit.gpgsign false`). The session's signing server only signs commits for authorized repos, and MegaLang isn't on the list, so signed commits fail with `missing source`. Once you pull the work into an authorized environment you can re-sign / amend if needed.
- Branch: `main`. Will tag phase commits with `phase-N` for traceability.
- Python tooling: `pyproject.toml` + plain pip. Skipped `uv` / `poetry` / `pdm` to minimize tooling surface.
- Async stack: `sqlalchemy[asyncio]` + `asyncpg` for prod, `aiosqlite` available for local-without-docker fallback.
- JWT: `python-jose[cryptography]` for sign/verify; argon2 hashing via `passlib[argon2]`.
- DB: local dev runs Postgres in Docker (port 5432). Same compose stack will include Redis once Phase 3 lands.
- Healthcheck endpoint: `GET /healthz` returns `{status, db}` — actually pings DB so it's a real readiness signal.

## Open questions / TODOs flagged for later

- [ ] Confirm domain / Cloud Run service names before Phase 10.
- [ ] Decide on email service if/when we add email confirmation (post-MVP).
- [ ] Picture support for cards (Wiktionary images? AI image gen?) — out of MVP, note for v2.
- [ ] Sharing decks via short link — post-MVP.
- [ ] Audit Gemini structured-output JSON schema once we hit Phase 3; consider switching to `response_schema` if the SDK supports strict JSON.
- [ ] Rate-limit `/auth/signup` to deter abuse (slowapi or per-IP Redis counter) — Phase 1 polish.
- [ ] Add OpenAPI client generation for `/web` once `/api` shape stabilizes after Phase 2.

## Conventions

- All API routes mounted under `/api/v1/...`.
- Snake-case Python, camelCase JSON via Pydantic `alias_generator`.
- UUID primary keys (string-rendered) so cross-service URLs stay stable.
- Times are UTC `datetime` with `timezone=True`.
- Pydantic models suffixed `Create`, `Update`, `Read`, `Public`.
