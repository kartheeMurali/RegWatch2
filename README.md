# RegWatch — Agentic Regulatory Compliance & HITL Review Gate

Minimalist compliance automation converting regulatory circulars (PDFs) into clause-level citations, mapped policy/control gaps, deterministic SLA tasks, and an auditable human-in-the-loop review queue.

## Architecture
- **API (`api/`)**: Python 3.11+, FastAPI, SQLAlchemy (SQLite), FAISS (`IndexFlatIP` + lexical overlap reranker), `pypdf`, OpenAI `gpt-4o` / Anthropic Claude Sonnet (with deterministic offline fallback), local `BAAI/bge-small-en-v1.5` embeddings (`fastembed`).
- **Web (`web/`)**: Next.js 14 (App Router), TypeScript, Tailwind CSS, `react-pdf`, TanStack Table, Zustand.
- **Samples (`samples/`)**: 4 Indian regulatory circular PDFs (RBI, SEBI, DPDP, IRDAI), `policies.csv` (25 sections), `controls.csv` (40 controls).

## Quickstart (Windows One-Shot)
```bat
run_regwatch.bat
```
This creates `venv`, installs Python + Node dependencies, generates sample PDFs, seeds SQLite + FAISS, and launches:
- Web UI: http://localhost:3000
- API Docs: http://localhost:8000/docs

## Quickstart (Docker Compose)
1. Copy `.env.example` to `.env` and optionally fill `OPENAI_API_KEY` (leave placeholder to run with the built-in deterministic compliance analyzer).
2. Build and start:
```bash
make build
make up
```
3. Seed sample circulars:
```bash
docker compose exec api python -m api.seed
```

## Calibrated Pipeline Defaults
- **Clause split patterns**: `Para X.Y`, `Clause X(a)`, `X.Y`
- **Hybrid retrieval**: FAISS top-15 + token overlap filter, reranked to top-5
- **Severity bands**: Critical `>= 0.80` (7d SLA), High `0.60–0.79` (30d), Medium `0.40–0.59` (60d), Low `< 0.40` (90d); due date capped at circular `effective_date`
- **Composite confidence**: `0.30` quote substring match + `0.25` retrieval score + `0.20` LLM self-confidence + `0.15` 3-sample consistency + `0.10` zero ambiguity flags (capped at `0.40` if quote mismatch)

## Key Endpoints
- `POST /pipeline/run` — Synchronous idempotent ingestion & analysis
- `GET /circulars` & `GET /circulars/{id}` — Circular metadata + clauses (`/pdf` streams raw PDF)
- `GET /obligations` — Filterable extracted obligations
- `GET /review-queue`, `POST /findings/{id}/approve|edit|reject` — HITL gate
- `GET /dashboard-metrics` & `GET /audit` — KPIs and paginated audit trail

## Smoke Verification
```bash
pytest api/tests -v
```
