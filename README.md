# SpendWise

SpendWise is a planned personal finance platform for Indian users. It will help people track spending, understand cash flow and test how a purchase or income shock would affect their savings.

**Status — Phase 1 application foundation.** The local dashboard shows live API and database status with responsive navigation and persistent themes. Other destinations are disabled. Authentication, financial workflows, external integrations and deployment remain pending.

## Run locally on Windows

Use Python 3.13.5 with the Windows Python launcher, Node.js 24 and npm. Local checks used Node 24.24.0 and npm 11.21.3. No Docker, database, credentials or environment files are required. Start two PowerShell terminals at the repository root.

### Backend

```powershell
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --no-access-log
```

On subsequent runs, activate the existing environment and start Uvicorn. If activation is restricted, use `.\.venv\Scripts\python.exe` in place of `python`. The pinned requirements reflect the verified Windows environment.

- [Health](http://127.0.0.1:8000/api/v1/health) returns HTTP 200 with `{"status":"ok","database":"not_configured"}` by default. A failed configured probe returns HTTP 503 and a degraded status.
- [Swagger UI](http://127.0.0.1:8000/docs) and [OpenAPI schema](http://127.0.0.1:8000/openapi.json) describe the public health route.

### Frontend

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open [SpendWise](http://127.0.0.1:5173/). Skip installation on subsequent starts with unchanged dependencies. Stop each server with Ctrl+C.

### Configuration

For overrides, copy the relevant [backend example](backend/.env.example) or [frontend example](frontend/.env.example) to `.env` in the same directory, edit it locally and restart. Never put secrets in Vite variables. The browser receives every exposed `VITE_*` value.

- `VITE_API_URL` includes `/api/v1`. Set `CORS_ORIGINS` to a JSON array of exact frontend origins. Outside development, no origins are allowed by default.
- Leave `DATABASE_URL` empty for Phase 1. For a future approved Neon connection, use the provider's PostgreSQL URL with TLS. Run Alembic from backend. No schema revisions exist yet.
- Firebase web and FCM variables are public configuration only. Keep Google credential files outside the repository. Server-side Firebase settings and `GEMINI_API_KEY` are reserved for later integrations.

### Verification

From backend with the virtual environment active, run `python -m pip check`, `python -m pytest -q` and `python -m alembic heads`. From frontend, run `npm.cmd run lint`, `npm.cmd test`, `npm.cmd run typecheck` and `npm.cmd run build`. The build includes type checking.

With both servers running on the default ports, run `node tests/browser.cjs` from the root with Chrome installed and Playwright resolvable by Node. The local check used an existing Playwright 1.62.1 installation via `NODE_PATH`. This optional browser harness is separate from app dependencies. It checks real HTTP traffic, themes, three viewport sizes, keyboard navigation and offline recovery. The manual GitHub Actions workflow covers unit tests and build checks only.

## Planned experience

- Enter transactions manually or map columns from a CSV. Review duplicates before importing.
- Explore INR balances, income and spending on a responsive [dashboard](docs/design/SpendWise.png) in light or dark mode.
- Test purchases and financial stress scenarios without changing actual records. Try the same workflows with isolated synthetic data.
- Later releases expand budgeting, goals, forecasts, alerts, reports and explanations through Gemini.

The [roadmap](docs/ROADMAP.md) covers all 44 features and the proposed MVP checks.

## Architecture and planned stack

The feature-based web client calls REST endpoints under `/api/v1`. The backend is a domain-oriented modular monolith. Following pragmatic Clean Architecture, domain logic stays independent of storage and external providers. Application services coordinate writes through injected repositories. Background work runs selectively after commit.

| Area | Choices |
| --- | --- |
| Web | Node.js 24, React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Lucide, Plotly |
| API and data | Python 3.13, FastAPI, Pydantic, SQLAlchemy, PostgreSQL, Alembic |
| Identity and messaging | Firebase Authentication and Firebase Cloud Messaging |
| Analysis | Pandas, NumPy, Scikit-learn, Statsmodels and separate Power BI reporting |
| Assistant | Gemini API with validated backend functions and deterministic financial calculations |
| Verification | Pytest, Postman, Selenium and GitHub Actions |
| Hosting targets | Vercel for web, Render for API and Neon for PostgreSQL, conditional on free-tier availability |

The foundation dependencies are locked in [package-lock.json](frontend/package-lock.json) and [requirements.txt](backend/requirements.txt). The frontend uses local shadcn/ui-style primitives and configuration. The Python backend separates API handling, health checks and database infrastructure. Business domains will be added with their approved features. Docker remains deferred.

## Requirements

Read the original [PRD v2.0](docs/SpendWise_PRD.docx) and [SRS v4.0](docs/SpendWise_SRS.pdf) with the [approved decisions](docs/DECISIONS.md). The decisions identify specific overrides. See [development guidelines](AGENTS.md) for implementation rules.
