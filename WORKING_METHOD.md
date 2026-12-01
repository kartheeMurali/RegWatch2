# RegWatch — Working Method & Operational Runbook

## 1. What RegWatch Does (One Paragraph)

RegWatch converts raw regulatory circulars (PDFs from RBI, SEBI, DPDP, IRDAI, or any trusted regulatory domain) **and your own company policy documents** into a structured, auditable compliance gap register. It extracts normative obligations clause by clause, maps them against your internal policies and controls using hybrid semantic + lexical search, scores each gap deterministically, and **gates every remediation task behind a human officer review** before it is published.

---

## 2. Architecture Overview

```
┌────────────────────────────────────────────────────────────┐
│                   Web UI  (Next.js 14)                     │
│  /library · / · /circulars/[id] · /review · /audit        │
└──────────────────────────┬─────────────────────────────────┘
                           │ HTTP REST (JSON)
                           ▼
┌────────────────────────────────────────────────────────────┐
│                  FastAPI Backend (Python 3.11+)            │
│  /library  /pipeline/run  /review-queue  /audit  /circulars│
└───────┬────────────────┬───────────────┬────────────────────┘
        │                │               │
   pypdf +          FAISS IndexFlatIP  LLM (OpenAI gpt-4o /
   Regex Clause     + Lexical Overlap  Anthropic Claude) or
   Splitter         Hybrid Retrieval   deterministic fallback
        │                │               │
        └────────────────▼───────────────┘
                   SQLite + FAISS Index on disk (/data/)
```

---

## 3. The 7-Stage Synchronous Pipeline

| Stage | What Happens |
|-------|-------------|
| **1. Ingest & Split** | pypdf extracts text with page numbers; regex detects `Para X.Y`, `Clause X(a)`, or `X.Y` headers and splits into discrete clauses |
| **2. Embed & Index** | Each clause is embedded with `BAAI/bge-small-en-v1.5` (local) or `text-embedding-3-small` (OpenAI) and added to the FAISS `IndexFlatIP` index |
| **3. Extract Obligations** | LLM (or deterministic analyzer) identifies sentences containing `shall`, `must`, `required`, `shall not` and extracts: `what`, `who`, `by_when`, `obligation_type`, `recurrence`, `verbatim_quote`, `confidence` |
| **4. Map to Policies/Controls** | Hybrid retrieval: FAISS top-15 dense search + token overlap re-rank to top-5 candidates; LLM judge returns `COVERED`, `PARTIAL`, or `NOT_COVERED` |
| **5. Gap Analysis** | Deterministic severity score + SLA: Critical ≥0.80 (7d), High 0.60-0.79 (30d), Medium 0.40-0.59 (60d), Low <0.40 (90d); due date capped at circular `effective_date` |
| **6. Draft Remediation** | Concise policy redline (1–3 sentences) + 1–3 action items with acceptance criteria and assigned owner |
| **7. Queue for Review** | All action items start as `DRAFT_BLOCKED` — nothing is published until an officer Approves, Edits, or Rejects. Every action writes to `audit_log`. |

---

## 4. Document Library — How to Add Your Own Documents

### A. Upload Company Policies (PDF)

1. Go to **Library** (top nav).
2. Set **Document Kind = Company / Internal**.
3. Fill in Regulator/Source = `COMPANY`, your Reference Code (e.g. `POL-SEC-2024`), title, and optional dates.
4. Select your PDF file (up to 50 MB).
5. Click **Upload PDF**.

Uploaded documents appear in the library table under "Company / Internal Policies".

### B. Fetch Live Regulatory Circulars from the Web

1. Go to **Library** → "Fetch Regulatory Circular from Web".
2. Paste a **direct PDF URL** from a trusted regulatory domain:
   - `rbi.org.in` → RBI Master Directions, Notifications
   - `sebi.gov.in` → SEBI Circulars
   - `meity.gov.in` → DPDP Rules
   - `irdai.gov.in` → IRDAI Master Circulars
3. Fill in Regulator label, Reference No., and optional title.
4. Click **Fetch & Ingest Circular**.

> **Security note:** Only URLs from the pre-approved regulatory domain allow-list are fetched. Arbitrary internet URLs are blocked.

### C. Update Internal Policies Baseline (CSV)

For large policy libraries, edit the seed CSV files directly:

**`samples/policies.csv`** — columns: `policy_code, section, title, text, owner, version`
**`samples/controls.csv`** — columns: `control_code, description, owner, system, frequency`

Then reset and re-seed:
```cmd
del data\regwatch.db
del data\faiss.index*
venv\Scripts\python.exe -m api.seed
```

---

## 5. Scope Selector — Choosing What to Scan

The **Scope Selector** (in the Library page) lets you decide which documents are analyzed in the next pipeline run:

| Button | Effect |
|--------|--------|
| **All** | Selects every document in the library |
| **Company Only** | Selects only your uploaded internal policy PDFs |
| **Regulatory Only** | Selects only the regulatory circulars |
| **Clear** | Deselects all |
| **Save Scope** | Persists the selection to `data/scope.json` |
| **Run Scan (N selected)** | Saves scope and immediately triggers the pipeline |

If no scope is saved, clicking **Run Scan** in the top nav bar falls back to the 4 bundled sample circulars.

---

## 6. Human-in-the-Loop (HITL) Review Gate

Every extracted gap enters the **Review Queue** as `PENDING_REVIEW`. Action items are `DRAFT_BLOCKED` until:

| Officer Action | Outcome |
|----------------|---------|
| **Approve** | Gap → `APPROVED`; action items → `OPEN`; tracking IDs assigned |
| **Edit** | Gap → `EDITED`; officer can override severity band, due date, and policy redline |
| **Reject** (reason required) | Gap → `REJECTED`; action items → `CANCELLED` |

Every action is recorded in `audit_log` with full before/after JSON state, actor name, and timestamp.

---

## 7. Confidence Scoring (Composite, 0–1)

| Signal | Weight | Condition for Full Score |
|--------|--------|--------------------------|
| Verbatim quote is exact substring of clause | 30% | `verbatim_quote in clause.text` → True |
| Retrieval score of top mapped control/policy | 25% | High hybrid (dense + lexical) similarity |
| LLM self-confidence | 20% | LLM returns confidence ≥ 0.9 |
| Self-consistency (3 LLM samples) | 15% | Same obligation count in all 3 runs |
| Zero ambiguity flags | 10% | No `QUOTE_MISMATCH` or `LOW_RETRIEVAL_MATCH` |

**Cap**: If `verbatim_quote` fails the substring check, the entire composite is capped at **0.40** regardless of other signals.

**Chip colors**: 🟢 ≥85% · 🟡 60–85% · 🔴 <60%

---

## 8. Idempotency & Re-runs

The pipeline is **idempotent** — re-running on the same PDF (identified by SHA-256 hash) skips already-processed documents. To force a re-analysis after editing a policy CSV or clause split rules:

```cmd
del data\regwatch.db
del data\faiss.index*
venv\Scripts\python.exe -m api.seed
```

---

## 9. Quick Reference — API Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/pipeline/run` | Synchronous scan (respects saved scope) |
| `GET` | `/library/documents` | List all ingested documents |
| `POST` | `/library/upload` | Upload a company/regulatory PDF |
| `POST` | `/library/fetch-web` | Fetch a PDF from a trusted regulatory URL |
| `DELETE` | `/library/documents/{id}` | Remove document and all derived data |
| `POST` | `/library/set-scope` | Save scan scope |
| `GET` | `/circulars/{id}/pdf` | Stream PDF bytes for the viewer |
| `GET` | `/obligations` | Filterable extracted obligations |
| `GET` | `/review-queue` | HITL queue (filterable by status/regulator) |
| `POST` | `/findings/{id}/approve\|edit\|reject` | Officer review actions |
| `GET` | `/dashboard-metrics` | KPIs for the dashboard |
| `GET` | `/audit` | Paginated audit log |

---

## 10. Running the App

### Local (Windows — one command)
```cmd
run_regwatch.bat
```
Opens:
- Web UI → `http://localhost:3000`
- API Docs → `http://localhost:8000/docs`

### Docker Compose
```bash
cp .env.example .env        # add OPENAI_API_KEY if using live LLM
make build
make up
docker compose exec api python -m api.seed
```

### Manual dev start
```powershell
# Terminal 1 — API
Set-Location c:\NewStuff
venv\Scripts\uvicorn.exe api.main:app --reload --port 8000

# Terminal 2 — Web
Set-Location c:\NewStuff\web
npm run dev
```

### Run Tests
```cmd
venv\Scripts\python.exe -m pytest api/tests -v
```
