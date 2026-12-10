# TalentLens

Local-first, privacy-preserving resume screening web application built with **FastAPI**, **SQLAlchemy**, **SQLite**, **Alembic**, and **Qwen3** embedding/reranker models.

## Core Privacy & Decision Principles
- **Private JDs stay private:** Candidate endpoints never return `private_jd`, scores, ranks, flags, or skill match results for company jobs.
- **Public registration is candidate-only:** Admin accounts are created exclusively via `scripts/create_admin.py`.
- **PII masking before scoring:** Emails, phones (including `+91`), URLs, LinkedIn/GitHub links, addresses, PIN/ZIP codes, DOB, age, gender, nationality, religion, marital status, and candidate names are masked before scoring.
- **No model can verify whether resume claims are true:** Scoring and anti-gaming checks only measure textual/skill alignment and structural signals in the submitted document.
- **A human makes every hiring decision:** Scores and flags are advisory only and never auto-reject candidates.
- **Local models only:** No resume text is sent to external third-party APIs.

---

## Quick Setup (Windows PowerShell)

1. **Create and prepare virtual environment (Python 3.11+):**
   ```powershell
   py -m venv fresh_env
   .\fresh_env\Scripts\python.exe -m pip install -r requirements.txt
   ```
   *(If `py` is not registered on your system, substitute `python -m venv fresh_env`.)*

2. **Configure environment:**
   Copy `.env.example` to `.env` and customize `SECRET_KEY` and admin credentials.

3. **Run database migrations & bootstrap admin:**
   ```powershell
   .\fresh_env\Scripts\python.exe -m alembic upgrade head
   .\fresh_env\Scripts\python.exe scripts\create_admin.py
   ```

4. **Optional — seed demo jobs and applications:**
   ```powershell
   .\fresh_env\Scripts\python.exe scripts\seed_data.py
   ```

5. **Run the web server & UI:**
   ```powershell
   .\fresh_env\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
   ```
   Open `http://127.0.0.1:8000` in your browser.

---

## Model Tiers, Hardware & Download Sizes

When `SCORER_BACKEND=qwen`, TalentLens loads a two-stage local pipeline (Stage 1 embedding top-5 lines per requirement -> Stage 2 causal reranker probability):

| Tier (`MODEL_TIER`) | Embedding Model | Reranker Model | First-Time Download Size | Recommended Hardware |
| :--- | :--- | :--- | :--- | :--- |
| `light` (default) | `Qwen/Qwen3-Embedding-0.6B` | `Qwen/Qwen3-Reranker-0.6B` | ~2.4 GB total | CPU (16 GB RAM) or 4–8 GB GPU |
| `balanced` | `Qwen/Qwen3-Embedding-4B` | `Qwen/Qwen3-Reranker-4B` | ~16 GB total | 16–24 GB VRAM GPU |
| `max` | `Qwen/Qwen3-Embedding-8B` | `Qwen/Qwen3-Reranker-8B` | ~32 GB total | 32+ GB VRAM GPU |

Optional entity detection (`NER_ENABLED=true`): `dslim/bert-base-NER` (~430 MB). Entities (`ORG`, `LOC`) are admin-only and never affect scores.

### Switching Tiers
1. Install PyTorch and Hugging Face Transformers:
   `.\fresh_env\Scripts\python.exe -m pip install torch transformers accelerate`
2. Set `SCORER_BACKEND=qwen` and `MODEL_TIER=light` (or `balanced` / `max`) in `.env`, or change the active `model_tier` in the Admin **Settings & Safety** tab (`PUT /api/admin/settings`).

---

## Environment Variables

See [`.env.example`](.env.example) for the complete list:
- `DATABASE_URL`: SQLAlchemy connection string (default `sqlite:///./test.db`)
- `SECRET_KEY`: JWT signing secret
- `ADMIN_EMAIL` / `ADMIN_PASSWORD`: Credentials used by `scripts/create_admin.py`
- `SCORER_BACKEND`: `fake` (tests/demos) or `qwen`
- `MODEL_TIER`: `light` | `balanced` | `max`
- `SEMANTIC_WEIGHT` / `SKILL_WEIGHT`: Default `0.6` / `0.4`
- `STRONG_THRESHOLD` / `PARTIAL_THRESHOLD`: Default `0.72` / `0.45`
- `RETENTION_DAYS`: Default `180`
- `SELF_CHECK_LIMIT_PER_HOUR`: Default `10`
- `LOGIN_RATE_LIMIT_PER_MIN`: Default `10`
- `CSRF_ENABLED`: `true` (double-submit `csrf_token` cookie + `X-CSRF-Token` header)
- `STUCK_PENDING_MINUTES`: Default `10`

---

## Evaluation & Calibration

Evaluate ranking quality (Precision@N, Spearman rank correlation) per runnable tier and compute suggested thresholds from labeled data:
```powershell
.\fresh_env\Scripts\python.exe scripts\evaluate.py --csv scripts\sample_labeled.csv --backend auto --top-n 3
```

---

## Running Tests

Tests run with `SCORER_BACKEND=fake` without downloading Hugging Face weights:
```powershell
.\fresh_env\Scripts\python.exe -m pytest -v
```
