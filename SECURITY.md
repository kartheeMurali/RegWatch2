# RegWatch — Security Architecture & Threat Model

## 1. Executive Summary

RegWatch is a local-first, single-tenant compliance automation tool designed to run inside your corporate network or on a secured server. It **does not expose a public endpoint by default**. All sensitive data (PDF content, extracted obligations, policy text) stays on-disk within the `./data/` directory.

---

## 2. Surface Area Inventory

| Component | Exposure | Notes |
|-----------|----------|-------|
| FastAPI backend | `localhost:8000` by default | No external auth in dev mode; add reverse proxy + auth in prod |
| Next.js frontend | `localhost:3000` | CORS is set to `allow_origins=["*"]` in dev; restrict in prod |
| SQLite database | Disk-only (`./data/regwatch.db`) | No network socket; protected by OS file permissions |
| FAISS index | Disk-only (`./data/faiss.index`) | Binary format, no network exposure |
| Uploaded PDFs | Disk-only (`./data/company/`, `./data/regulatory/`) | Stored under the data volume |
| OpenAI / Anthropic API | Outbound HTTPS only | API key stored in `.env`; never logged or returned to frontend |

---

## 3. Input Validation & Injection Defenses

### 3.1 PDF Upload Endpoint (`POST /library/upload`)
| Control | Implementation |
|---------|---------------|
| File type check | Extension must be `.pdf` AND Content-Type validated |
| File size cap | Reject files > 50 MB before writing to disk |
| Filename sanitization | Only `[a-zA-Z0-9\-_.]` characters retained; no path traversal possible |
| Destination pinning | File is written to `./data/<kind>/` — no user-controlled path segments |
| SHA-256 deduplication | Duplicate files are detected without re-writing to disk |
| SQL injection | All DB operations use SQLAlchemy ORM with parameterized queries |
| XSS | File content is never rendered as HTML; `react-pdf` renders inside a sandboxed canvas |

### 3.2 Web Fetch Endpoint (`POST /library/fetch-web`)
| Control | Implementation |
|---------|---------------|
| Domain allow-list | Only 7 pre-approved government regulatory domains are permitted (checked before the HTTP request is made) |
| SSRF protection | Blocks private RFC-1918 ranges, localhost, and `.local` TLDs via domain-name check |
| Content-Type check | Rejects responses with non-PDF `Content-Type` unless URL ends in `.pdf` |
| Size cap | Rejects payloads > 20 MB |
| Redirect following | `httpx` follows HTTPS redirects only (no downgrade to HTTP) |
| User-Agent disclosure | Sends `RegWatch-Compliance-Agent/1.0` — transparent identity |

### 3.3 Review Queue Actions
| Control | Implementation |
|---------|---------------|
| Reject requires reason | 422 error returned if `reason` is empty or < 3 chars |
| Before/After JSON | Full state snapshots recorded in `audit_log` |
| Actor field | Defaults to `"Compliance Officer"`; replace with SSO identity in production |
| SQL | Parameterized ORM queries throughout |

---

## 4. API Security Controls

### 4.1 CORS Policy
In `api/main.py`, CORS is currently permissive:
```python
allow_origins=["*"]
```
**Production hardening required:**
```python
allow_origins=["https://regwatch.yourcompany.com"]
```

### 4.2 Authentication (Missing — Add Before Production)
RegWatch ships **without authentication** (intentional for hackathon/demo). Before production:

**Option A — API Key Header** (simplest):
```python
from fastapi.security import APIKeyHeader
api_key_header = APIKeyHeader(name="X-RegWatch-Key")
```

**Option B — OAuth2 / OIDC** (recommended for enterprise):
- Add `python-jose` + `python-multipart`
- Integrate with Azure AD, Okta, or Google Workspace
- Map compliance officer roles to `approve`, `edit`, `reject` scopes

**Option C — Reverse Proxy Auth** (nginx/Caddy with `auth_request`):
- Easiest retrofit — zero app code changes
- Terminate TLS + enforce SSO at the proxy layer

### 4.3 Rate Limiting (Missing — Add Before Production)
Add `slowapi`:
```python
from slowapi import Limiter
limiter = Limiter(key_func=get_remote_address)
@app.post("/library/upload")
@limiter.limit("10/minute")
async def upload_document(...): ...
```

### 4.4 Request Logging
Every request is logged with method, path, status code, and latency by the `request_logging_middleware`. Logs are written to stdout (capture with Docker log driver or systemd journal).

---

## 5. Data Handling

### 5.1 PDF Content
- PDFs are stored on disk; text is extracted by `pypdf` and stored in `clauses.text` (SQLite).
- **No PII is intentionally extracted.** However, if a regulatory circular contains personal data, it will be stored. Apply access controls and encryption at the OS/volume level.

### 5.2 LLM API Calls (OpenAI / Anthropic)
- Clause text and obligation details are sent to the configured LLM provider.
- **Review your LLM provider's data processing agreement** before ingesting confidential internal policy content.
- To keep all processing local, set `EMBEDDINGS=local` and `LLM_PROVIDER=` (blank) in `.env` — the deterministic fallback analyzer runs entirely offline.

### 5.3 `.env` File
```
OPENAI_API_KEY=sk-...        ← Never commit to git
ANTHROPIC_API_KEY=sk-ant-... ← Never commit to git
```
Add `.env` to `.gitignore`:
```
echo ".env" >> .gitignore
echo "data/" >> .gitignore
```

### 5.4 SQLite
- File path: `./data/regwatch.db`
- In production, restrict OS permissions: `chmod 600 data/regwatch.db`
- For multi-user deployments, migrate to PostgreSQL.

---

## 6. Audit Trail Integrity

Every compliance officer action (`APPROVE_FINDING`, `EDIT_FINDING`, `REJECT_FINDING`, `DOCUMENT_UPLOADED`, `DOCUMENT_DELETED`) is recorded in `audit_log` with:
- Full before/after JSON state snapshots
- Actor name (extend to SSO identity in production)
- UTC timestamp

**Gap:** The current `audit_log` table is append-only by convention only. For regulatory-grade immutability, consider:
- PostgreSQL with row-level security and append-only triggers
- Exporting to an immutable object store (AWS S3 Object Lock / Azure Immutable Blob)

---

## 7. Transport Security (Production)

For production deployments behind a reverse proxy:

```nginx
server {
    listen 443 ssl http2;
    server_name regwatch.yourcompany.com;

    ssl_certificate     /etc/ssl/certs/regwatch.crt;
    ssl_certificate_key /etc/ssl/private/regwatch.key;
    ssl_protocols       TLSv1.2 TLSv1.3;
    ssl_ciphers         HIGH:!aNULL:!MD5;

    add_header Strict-Transport-Security "max-age=63072000; includeSubDomains" always;
    add_header X-Content-Type-Options    nosniff;
    add_header X-Frame-Options           DENY;
    add_header Content-Security-Policy   "default-src 'self'; script-src 'self' 'unsafe-eval'; style-src 'self' 'unsafe-inline'";

    location /api/ {
        proxy_pass http://localhost:8000/;
    }
    location / {
        proxy_pass http://localhost:3000/;
    }
}
```

---

## 8. Docker Security Hardening

The provided `Dockerfile.api` runs as `root` by default. Add a non-root user:
```dockerfile
RUN addgroup --system regwatch && adduser --system --ingroup regwatch regwatch
USER regwatch
```

Recommended `docker-compose.yml` additions:
```yaml
services:
  api:
    read_only: true
    tmpfs:
      - /tmp
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
```

---

## 9. Dependency Security

| Package | Purpose | Audit status |
|---------|---------|--------------|
| `fastapi` 0.115.6 | Web framework | No critical CVEs at time of build |
| `pypdf` 5.1.0 | PDF parsing | PDF parsing is inherently risky with untrusted inputs; run in sandboxed container |
| `faiss-cpu` 1.9.0 | Vector search | Local compute only; no network exposure |
| `fastembed` 0.4.2 | Local embeddings | Downloads model on first run from HuggingFace Hub |
| `httpx` 0.28.1 | HTTP client for LLM/web-fetch | Explicit timeout; domain allow-list enforced |
| `next` 14.2.18 | Frontend | Contains known vulnerability — upgrade to 15.x in production |
| `react-pdf` 9.x | PDF viewer | Renders inside canvas; no HTML injection |

**Run dependency audit:**
```bash
# Python
pip-audit -r api/requirements.txt

# Node
cd web && npm audit
```

---

## 10. Recommended Production Hardening Checklist

- [ ] Restrict CORS to your exact frontend domain
- [ ] Add authentication (OAuth2 / API key / SSO)
- [ ] Add rate limiting on upload and fetch endpoints
- [ ] Rotate `.env` secrets into a secrets manager (AWS Secrets Manager, HashiCorp Vault)
- [ ] Enable TLS with valid certificate on reverse proxy
- [ ] Set `APP_ENV=production` (disables `--reload`, enables structured JSON logging)
- [ ] Add `X-Content-Type-Options`, `X-Frame-Options`, and `Content-Security-Policy` headers
- [ ] Run API container as non-root user
- [ ] Export audit logs to immutable object storage
- [ ] Upgrade `next` to 15.x to clear known CVE
- [ ] Review LLM provider DPA before sending internal policy content
- [ ] Add `.env` and `data/` to `.gitignore`
