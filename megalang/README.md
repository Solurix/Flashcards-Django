# MegaLang

Multilingual flashcard and quiz study platform. Successor to the Django Flashcards app — FastAPI backend, Next.js frontend, AI-assisted translations via Gemini with a free-tier fallback.

See [PLAN.md](./PLAN.md) for the full build plan and [NOTES.md](./NOTES.md) for the running log.

## Quick start (local dev)

Requires Docker and Docker Compose.

```bash
cp .env.example .env
docker compose up --build
```

API available at <http://localhost:8000>, OpenAPI docs at <http://localhost:8000/docs>.

## Stack

- **API**: FastAPI, SQLAlchemy 2.0 async, Postgres, Alembic
- **Web**: Next.js (App Router), TypeScript, Tailwind, shadcn/ui (added in Phase 5)
- **AI**: Gemini for complex translations and enrichment; MyMemory for simple word lookups
- **Hosting**: GCP Cloud Run + Cloud SQL + Upstash Redis
