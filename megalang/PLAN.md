# MegaLang — Build Plan

A multilingual flashcard / quiz study platform. Successor to the Django flashcards app, rewritten with a FastAPI backend, Next.js frontend, and AI-assisted translations.

## Decisions (locked)

| Area | Choice |
|---|---|
| Backend | FastAPI + SQLAlchemy 2.0 (async) + Alembic |
| Database | Postgres (Cloud SQL in prod, local Postgres via Docker for dev) |
| Background jobs | Cloud Tasks → Cloud Run worker endpoint (prod); inline / `BackgroundTasks` for dev |
| Cache / rate-limit | Upstash Redis (prod), local Redis via Docker for dev |
| Frontend | Next.js (App Router) + TypeScript + Tailwind + shadcn/ui |
| Auth | Hand-rolled JWT (access + refresh), argon2 password hashing |
| Spaced repetition | FSRS (via `fsrs` pip package) |
| AI provider | Gemini (`gemini-2.5-flash` / `gemini-2.0-flash`) on free tier, used only for complex translations & enrichment |
| Free translation tier | MyMemory API (single words), with self-hostable LibreTranslate fallback |
| TTS | Browser `SpeechSynthesis` in MVP; upgrade path to Google Cloud TTS |
| Hosting | GCP Cloud Run (api + web), Cloud SQL Postgres, Upstash Redis, Secret Manager |
| Scope (MVP) | Email/password auth, decks (2–5 languages), cards w/ enrichment, flashcard study, quizzes, AI deck generation. No email confirmation, no public sharing, no guest mode in v1. |

## Translation pipeline

```
translate(word, src, tgt, context) →
  1. cache lookup (Postgres TranslationCache, hash(source, src, tgt))
  2. if single-word & common script: MyMemory  → return when match_score > 0.7
  3. else (multi-word, idiom, enrichment needed, low confidence):
       Gemini batched call (up to 20 words / call) returning structured JSON:
         { translation, ipa, definition, examples[2], synonyms[] }
  4. write-back to cache, return
```

## Data model (target)

```
User(id, email, password_hash, created_at)
Deck(id, user_id, name, description, languages[2..5], created_at, updated_at)
Concept(id, deck_id, notes,
        fsrs_difficulty, fsrs_stability, fsrs_due_at, fsrs_reps, fsrs_state)
Translation(id, concept_id, language,
            word, ipa, definition, synonyms[], examples[],
            source: enum('manual'|'free_api'|'ai'), confidence, audio_url?)
StudyReview(id, concept_id, user_id, mode, rating, reviewed_at)
TranslationCache(hash PK, source, src_lang, tgt_lang, payload jsonb, created_at)
TranslationJob(id, status, deck_id, concept_id?, error?, created_at)
```

## Quiz formats (all in MVP)

1. **Multiple choice (translation)** — distractors from sibling concepts in same deck.
2. **Type the answer** — fuzzy match (Levenshtein ≤ 2, ignore diacritics & case).
3. **Matching pairs** — drag/drop two language columns.
4. **Fill-in-the-blank** — uses AI `examples[]` already on the card; blank the target word.

## AI-only features

- **Translation enrichment**: definitions, IPA, example sentences, synonyms.
- **AI deck generation**: "30 intermediate Spanish kitchen vocab cards in en/es/pl" → Gemini fills the deck.
- **Improve translation**: per-card button to re-run with Gemini and update.

## Phases

| # | Scope | Status |
|---|---|---|
| 0 | Repo scaffold, Docker, Alembic, healthcheck | done |
| 1 | Auth: signup, login, JWT issue + refresh, /me | done |
| 2 | Deck + Concept + Translation CRUD | done |
| 3 | Translation service: cache + MyMemory + Gemini batched | done |
| 4 | Background translation jobs via Cloud Tasks-compatible worker endpoint | — |
| 5 | Frontend: auth, deck list, deck detail, card editor | — |
| 6 | FSRS + flashcard study UI | — |
| 7 | Quiz generation + 4 quiz UIs | — |
| 8 | AI deck generation from prompt | — |
| 9 | TTS, polish, error states | — |
| 10 | Cloud Run deploy + Cloud SQL + Secret Manager | — |

See `NOTES.md` for in-flight decisions, gotchas, and TODOs that come up during build.

## Repo layout

```
/api                   FastAPI app
  /app
    main.py            FastAPI entrypoint
    config.py          pydantic-settings
    db.py              async SQLAlchemy session
    auth/              JWT + deps
    models/            SQLAlchemy models
    schemas/           Pydantic
    routers/           auth, decks, concepts, translate, study, quiz, generate
    services/          translation, gemini, fsrs, quiz_builder
    workers/           task handler endpoints
  alembic/             migrations
  pyproject.toml
  Dockerfile

/web                   Next.js (app router) — Phase 5+
/infra                 cloudbuild.yaml, terraform (optional)
docker-compose.yml     local dev: postgres, redis, api
```

## Cost guard-rails

- Gemini free tier: 15 RPM, 1500 req/day on `gemini-2.0-flash`. Batch up to 20 words per call.
- Cloud SQL min cost ~$10/mo; Cloud Run free tier covers light dev; Cloud Tasks free to 1M/mo.
- Hard rate limit per user on AI endpoints (`/translate/ai`, `/decks/generate`).
