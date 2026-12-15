# TalentLens

Local-first resume screening and job matching application
using contextual skill matching, Hugging Face NLP models,
and evidence-based scoring.

TalentLens supports human recruiters and provides candidates
with a private resume self-check.

**Scoring engine:** 4.3-evidence

**Status:** Development and validation baseline.

## Features

### Candidate

- Registration and secure authentication.
- Browse published jobs.
- Submit PDF and DOCX resumes.
- Replace resumes and track application status.
- Private resume and job description self-check.
- Personal data deletion.

### Administrator

- Create, edit and publish jobs.
- Analyse, rank and compare applicants.
- Inspect requirement-level evidence.
- Review missing skills and screening flags.
- Export applicant results.
- Configure supported runtime settings.

### Security and reliability

- Argon2id password hashing.
- Legacy password hash upgrade on successful authentication.
- JWT authentication and CSRF protection.
- Role-based endpoint authorization.
- Login rate limiting per account and IP.
- Heuristic personal information masking.
- Persistent database-backed analysis queue.
- Resume replacement invalidates previous analysis generations.
- Atomic resume submission and queue persistence.
- Stale worker protection.
- Bounded automatic recovery retries.
- Resume file cleanup following failed submissions.
- SQLite foreign key enforcement and retention cleanup.

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | React, Vite, Tailwind CSS, React Router |
| Backend | Python 3.11, FastAPI, Pydantic |
| Database | SQLite, SQLAlchemy, Alembic |
| NLP | Hugging Face Transformers, Sentence Transformers |
| Deep learning | PyTorch |
| Security | Argon2id, JWT, CSRF |
| Testing | pytest, Vitest, React Testing Library |

## NLP models

### Recommended CPU backend: SBERT

| Purpose | Model |
| --- | --- |
| Embedding | BAAI/bge-base-en-v1.5 |
| Reranking | BAAI/bge-reranker-base |

### Alternative backend: Qwen

| Purpose | Light-tier model |
| --- | --- |
| Embedding | Qwen/Qwen3-Embedding-0.6B |
| Reranking | Qwen/Qwen3-Reranker-0.6B |

Qwen also supports larger model tiers. These require
substantially more memory and compute.

The fake backend provides deterministic testing without
loading real NLP models. It must not be used for real
recruitment decisions.

Optional named entity recognition uses dslim/bert-base-NER.
NER is disabled by default and does not contribute to scores.

## Scoring engine

Version 4.3-evidence evaluates six factors:

- Practical experience.
- Technical skills.
- Semantic relevance.
- Projects.
- Education.
- Certifications.

The engine uses job-profile-aware factor weights,
requirement-level evidence retrieval, cross-encoder reranking,
contextual skill matching, skill aliases, transferable skills,
and employment duration analysis.

It distinguishes practical evidence from unsupported skills-list
mentions and penalizes missing job-relevant requirements.

Factors irrelevant to the job description may have their
weights redistributed. Missing relevant evidence is not
automatically treated as irrelevant.

Scores are advisory matching indicators, not probabilities
of candidate suitability or verified hiring outcomes.

## Installation (Windows PowerShell)

Run commands from the repository root.

### 1. Python environment

Python 3.11 is the validated Python version.

Create a virtual environment only if one does not exist:

```powershell
py -3.11 -m venv .venv
```

For a CPU-only installation:

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu

.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints-ml.txt

.\.venv\Scripts\python.exe -m pip check
```

The ML constraints record the tested dependency versions.
They are not a complete lockfile for every dependency.

If the existing environment is already working, do not
reinstall its dependencies unnecessarily.

### 2. Environment configuration

```powershell
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}

notepad .env
```

Generate a random secret:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

Set SECRET_KEY, ADMIN_EMAIL and a unique ADMIN_PASSWORD
in .env before starting the application.

The admin bootstrap requires a password between 12 and
1024 characters. Never commit the actual .env file.

### 3. Database setup

For a new database:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe scripts\create_admin.py
```

For an existing database, stop application processes and
create a verified backup before applying migrations.

Inspect the migration revision using:

```powershell
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic heads
```

After migration:

```powershell
.\.venv\Scripts\python.exe -m alembic check
```

Current migration head: 20261215_000004.

The admin bootstrap creates an administrator or updates
the password of an existing administrator. It does not
promote existing candidate accounts.

### 4. Start backend

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Backend: http://127.0.0.1:8000

API documentation: http://127.0.0.1:8000/docs

Health endpoint: http://127.0.0.1:8000/health

Model warm-up may take time. The health endpoint alone
does not verify NLP inference readiness.

### 5. Start frontend

In a separate terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Frontend: http://127.0.0.1:5173

The Vite development proxy forwards API requests to port 8000.

Use a Node.js version supported by the installed Vite version.

### 6. Production frontend build

```powershell
cd frontend
npm run build
```

Restart the backend after building.

The backend can serve the compiled React frontend from
frontend/dist. Without a compiled build, it may serve
the legacy frontend.

## Configuration

See [.env.example](.env.example).

| Setting | Code default |
| --- | --- |
| APP_ENV | development |
| DATABASE_URL | sqlite:///./test.db |
| SCORER_BACKEND | sbert |
| MODEL_TIER | light |
| SEMANTIC_WEIGHT | 0.6 |
| SKILL_WEIGHT | 0.4 |
| STRONG_THRESHOLD | 0.60 |
| PARTIAL_THRESHOLD | 0.35 |
| NER_ENABLED | false |
| RETENTION_DAYS | 180 |
| LOGIN_RATE_LIMIT_PER_MIN | 10 |
| STUCK_PENDING_MINUTES | 10 |
| CSRF_ENABLED | true |
| COOKIE_SECURE | false |

Some scoring settings can be overridden through the
administrator settings API.

The semantic and skill environment values do not describe
the complete six-factor scoring formula.

SELF_CHECK_LIMIT_PER_HOUR is retained for compatibility.
Candidate self-check currently has no hourly quota.
Concurrent scoring and input sizes are restricted separately.

### Offline model reuse

Configure HF_HOME to point to an existing Hugging Face cache.

Set HF_HUB_OFFLINE=1 only when every required model file
has already been downloaded.

The first real model run may require internet access.
Cached inference can run locally without model API calls.

## Architecture

```text
frontend/src/
  pages/          Candidate and administrator screens
  components/     Shared user interface components
  api/            API client
  auth/           Authentication and session handling
  test/           Frontend tests

backend/app/
  auth/           Authentication and authorization
  jobs/           Job management
  applications/   Resume submissions
  candidates/     Candidate endpoints and self-check
  admin/          Recruiter endpoints
  services/       Parsing, masking, scoring and analysis
  data/           Skill lexicon and relationships
  models/         Database models
  db/             Database connection
  tests/          Backend tests

alembic/          Database migrations
scripts/          Administration and evaluation utilities
```

## Background analysis

Analysis jobs are persisted in the database.

Typical states:

```text
pending -> running -> done
                  -> failed
```

The application periodically checks the persistent queue,
with a 30-second polling delay between recovery cycles.

Interrupted running analyses may be recovered after the
configured stale-analysis timeout.

Automatic interrupted-analysis recovery is limited to
three retries. Manual forced reanalysis resets the counter.

Replacing a resume invalidates the previous analysis
generation and clears stale results. New hidden-text
findings are persisted before background dispatch.

These mechanisms improve recovery but do not provide
exactly-once processing guarantees or a distributed
worker heartbeat.

## Privacy and recruitment principles

- Candidate endpoints must not expose private company JDs,
  recruiter scores, ranks, flags or private evidence.
- Personal information masking is heuristic and is not
  guaranteed to provide complete anonymization.
- Resume claims are not independently verified.
- Uploaded resumes and application databases contain
  sensitive information and must be protected.
- A human must make final recruitment decisions.
- Real-world accuracy and fairness require separate
  evaluation using representative labeled data.

## Testing

Backend:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

On memory-constrained CPU systems, run the Qwen test
group separately from the remaining backend tests.

Frontend:

```powershell
cd frontend
npm test
npm run lint
npm run build
```

Dependency and Git checks:

```powershell
.\.venv\Scripts\python.exe -m pip check
git diff --check
```

### Recorded development validation

| Test group | Confirmed result |
| --- | --- |
| Scoring 4.3 preliminary checks | 34/34 |
| SBERT scoring validation | 35/35 |
| Qwen scoring validation | 35/35 |
| Backend regression | 66/66 |
| Database migration validation | 59/59 |
| Background recovery regression | 25/25 |

These results were recorded during development.
They are not a substitute for final release validation.

Targeted concurrency validation and final browser
end-to-end validation remain pending confirmation.

### Synthetic scoring benchmark

| Scenario | SBERT | Qwen |
| --- | ---: | ---: |
| Strong matching resume | 99.01 | 97.63 |
| Partial match | 23.65 | 22.13 |
| Unrelated resume | 0.00 | 0.00 |
| Insufficient experience | 88.79 | 87.31 |
| Keyword stuffing | 4.76 | 4.76 |
| Project-only evidence | 46.25 | 46.21 |
| Empty resume | 0.00 | 0.00 |

These are synthetic scenario scores, not measured
real-world accuracy, fairness or hiring success rates.

## Deployment considerations

Before deployment:

- Configure HTTPS and secure cookies.
- Use unique credentials and a strong random secret.
- Enable production configuration and CSRF protection.
- Configure appropriate CORS origins.
- Protect databases, resume storage and backups.
- Review retention and privacy requirements.
- Evaluate scoring accuracy and fairness on labeled data.
- Complete browser and API workflow validation.

Login rate limiting and recovery locks are process-local.
Multi-worker or distributed deployments require additional
coordination and resource testing.

A hard process interruption can leave orphaned upload
files. Operational backup and cleanup procedures remain
necessary.

TalentLens is a development baseline, not a production
security or recruitment-quality certification.
