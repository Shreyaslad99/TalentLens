# TalentLens

Local-first, privacy-preserving resume screening and job matching application. TalentLens uses Hugging Face NLP models, contextual skill matching and evidence-based scoring to support human recruiters. It also provides a private resume self-check for candidates.

**Validated logic baseline:** v4.2.1 · **UI development branch:** `talentlens-ui-redesign`

## Features

- Candidate registration, login, job browsing, resume submission (PDF/DOCX), application tracking and private self-check.
- Admin job creation, editing, publishing, applicant analysis, ranking, comparison, CSV export and settings.
- Hybrid semantic and lexical evidence retrieval, cross-encoder reranking, contextual skill matching, skill aliases and directional skill relationships.
- JD-aware scoring across technical skills, semantic relevance, practical experience, projects, education and certifications.
- Experience-date parsing, overlapping employment range handling, analysis queue concurrency safeguards and stale-worker protection.

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | React, Vite, Tailwind CSS, React Router |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic |
| Database | SQLite, Alembic migrations |
| NLP | Hugging Face Transformers, Sentence Transformers, PyTorch |
| Testing | pytest, Vitest, React Testing Library |

## NLP models

The recommended CPU backend is `sbert` (the default in the supplied environment example).

| Role | Model |
| --- | --- |
| Embedding | `BAAI/bge-base-en-v1.5` |
| Cross-encoder reranker | `BAAI/bge-reranker-base` |

The embedding model retrieves relevant resume evidence; lexical retrieval complements semantic retrieval, and the reranker evaluates requirement/evidence pairs. Contextual skill matching distinguishes practical experience, skills-list mentions, partial knowledge and missing skills. Final scores combine relevant factors rather than treating semantic similarity as hiring suitability.

Alternative backends:

- `fake`: lightweight deterministic testing/demo backend; not a real NLP model.
- `qwen`: optional Qwen3 embedding/reranker pairs with light (0.6B), balanced (4B) and max (8B) tiers. Larger tiers require substantially more memory and compute.

Optional NER uses `dslim/bert-base-NER`; its entities are admin-only and do not affect scores.

## Quick start (Windows PowerShell)

Use the existing repository directory if you already have the project. No additional clone is needed.

### 1. Python environment

Python 3.11 is the tested version. Create a virtual environment only if one does not already exist.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

For CPU-only PyTorch, use the official PyTorch CPU installation instructions if needed. The first real NLP run requires downloading model weights; subsequent runs can reuse the cache.

### 2. Configure the environment

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Set a unique random `SECRET_KEY` and your own admin credentials in `.env`. Never commit this file. The example credentials are for development only.

### 3. Database and admin

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe scripts\create_admin.py
```

Optional demo data: `.\.venv\Scripts\python.exe scripts\seed_data.py` (use only a development database).

### 4. Start the backend

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Model warm-up may take time. API documentation: http://127.0.0.1:8000/docs

### 5. Start the React frontend

In a separate terminal, from the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Use a Node.js version supported by Vite 8 (Node 25.2.0 was used in the validated environment). Open the URL printed by Vite, normally http://localhost:5173. The development proxy forwards /api requests to port 8000.

Alternatively, run `npm run build` inside frontend before starting/restarting the backend, then open http://127.0.0.1:8000 to use the compiled React application. Without a React build, the backend may serve the legacy frontend.

### Reuse downloaded models (optional)

Set `HF_HOME` to your existing Hugging Face cache directory before launching Python. Set `HF_HUB_OFFLINE=1` only when all required model files are already cached. These are machine-specific settings.

## Configuration

See [ .env.example ](.env.example) for the supplied development configuration.

| Variable | Example value |
| --- | --- |
| APP_ENV | development |
| DATABASE_URL | sqlite:///./test.db |
| SCORER_BACKEND | sbert |
| MODEL_TIER | light |
| SBERT_EMBEDDING_MODEL | BAAI/bge-base-en-v1.5 |
| SBERT_RERANKER_MODEL | BAAI/bge-reranker-base |
| SEMANTIC_WEIGHT / SKILL_WEIGHT | 0.5 / 0.5 |
| STRONG_THRESHOLD / PARTIAL_THRESHOLD | 0.60 / 0.35 |
| NER_ENABLED | false |
| RETENTION_DAYS | 180 |
| SELF_CHECK_LIMIT_PER_HOUR | 100 (code default: 10) |
| LOGIN_RATE_LIMIT_PER_MIN | 10 |
| CSRF_ENABLED | true |
| COOKIE_SECURE | false (local HTTP only) |

Some scoring settings can be overridden through the admin settings API. The example values are development settings, not calibrated hiring thresholds.

## Architecture

```text
frontend/src/
  pages/          Candidate and admin screens
  components/     Shared UI components
  api/            HTTP client and API contracts
  auth/           Session and role handling
  test/           Frontend tests
backend/app/
  auth/           Authentication and authorization
  jobs/           Job management
  applications/   Resume submissions and application status
  candidates/     Candidate endpoints and private self-check
  admin/          Recruiter endpoints
  services/       Parsing, masking, scoring, skills, analysis
  data/           Skill lexicon and relationships
  models/         SQLAlchemy models
  db/             Database connection
  tests/          Backend tests
alembic/          Database migrations
scripts/          Admin bootstrap, demo data and evaluation
```

## Privacy and decision principles

- Candidate endpoints must not expose company private JDs, recruiter scores, ranks, flags or requirement evidence.
- Public registration creates candidate accounts only; admins are bootstrapped through the admin script.
- Personal identifiers are masked before scoring, including contact details and supported demographic identifiers. Masking is heuristic and is not a guarantee of complete anonymization.
- Resume scoring runs locally; model weights may be downloaded from Hugging Face during setup.
- No model verifies whether resume claims are true. Scores and flags are advisory, not automatic hiring or rejection decisions.
- A human makes every hiring decision.

## Testing and validation

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
cd frontend
npm test
npm run lint
npm run build
```

Recorded local validation for the v4.2.1 logic baseline:

| Check | Result |
| --- | --- |
| Backend automated tests | 66/66 passed |
| Frontend automated tests | 18/18 passed |
| Route/API integration checks | 20/20 passed |
| Database migrations and core imports | Passed |
| React production build | Passed |
| Frontend lint | 12 warnings outstanding |
| Complete browser end-to-end workflow | Not yet verified |

A four-scenario synthetic benchmark with real BGE models produced scores of 97.55 (excellent), 81.66 (matching), 20.98 (partial) and 0.20 (unrelated), with approximately 2.17 seconds per resume in one warm CPU run. These are illustrative benchmark results, not measured real-world accuracy or fairness.

For labeled-data evaluation:

```powershell
.\.venv\Scripts\python.exe scripts\evaluate.py --csv scripts\sample_labeled.csv --backend auto --top-n 3
```

## UI development handover

Work on `talentlens-ui-redesign` for visual changes. Keep `main` as the tested baseline. UI pages, shared components, styling and assets may be redesigned, while preserving routes, API request/response contracts, role restrictions, consent, error states and privacy behavior. Do not change scoring or database logic solely for visual redesign. Rerun the existing tests after changes.

## Deployment considerations

This is a tested development baseline, not a production security or hiring-quality certification. Before deployment, configure HTTPS, secure cookies, CSRF protection, strong unique credentials and secrets, and `APP_ENV=production`. Review data retention, access controls, rate limiting, model calibration and fairness. Complete real browser workflow testing and address remaining lint and development proxy error-handling issues.
