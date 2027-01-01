# SpendWise

SpendWise is a planned personal finance platform for Indian users. It will help people track spending, understand cash flow and test how a purchase or income shock would affect their savings.

**Phase 9** adds [Reports](http://localhost:5173/reports). Compare complete calendar periods, reconcile surplus with cash movements and combine sections. Save an A4 PDF or a UTF-8 CSV. Transaction statements use a single header and one row per posting. See the Phase 9 security note before deployment. Reinstall backend requirements in the project virtual environment before restarting the API. No migration is needed. See [scope, privacy, benchmarks and acceptance](docs/PHASE9.md).

**Phase 8** adds the [AI Assistant](http://localhost:5173/assistant). Ask about spending, compare months or model a purchase using your own records. The assistant uses local English rules and 26 read-only tools. No model or API key is needed. Conversation history is temporary. Open Calculations and assumptions to inspect how a response was derived. Stress answers separate spending runway, essential costs, protected allocations and future contributions. Deterministic processing is operational. Optional local Ollama inference and the synthetic-only Gemini demo have been tested with mocks only. See [questions, privacy, limitations and tests](docs/PHASE8.md).

**Phase 7** adds [Financial outlook](http://localhost:5173/analytics/forecast) under Analytics. Compare the next one, three or six months of spending, income, closing cash and savings with scheduled bills and loan payments. Review unusual activity and inspect historical model errors in Methods. Model comparisons start after four consecutive closed months with activity. Six months enable comparison of two three-month averages. Open Calculation breakdown in Cash flow to reconcile each month. See [coverage, assumptions and verification](docs/PHASE7.md). Forecasts are read-only and use the existing schema.

**Phase 6** adds [Budgets](http://localhost:5173/budgets), monthly and category limits, planned recurring payments and an in-app notification bell. See the [calculation rules, verification and review guide](docs/PHASE6.md). Alerts refresh on demand. Bills require explicit payment or linking.

**Phase 5C** adds [Financial Stress Test](http://localhost:5173/decision-lab/stress) alongside the Purchase Simulator. Combine income, expense and debt changes, test adjustments and compare funded months, gross reserve draws, goal completion dates and recovery. See the [stress engine and acceptance guide](docs/PHASE5C.md). Simulations use current records read-only. Saving a scenario writes a separate hypothetical plan.

**Phase 5B** adds the [Financial Decision Lab](http://localhost:5173/decision-lab). Compare cash, EMI, down payments and waiting with current balances and explicit estimates. Review monthly deficits, protected liquidity, dated savings and separate liquidity and sustainability dates. Only explicitly saved scenarios persist. See [rules, limitations and acceptance tests](docs/PHASE5B.md).

**Phase 5A planning.** Open [Savings & Goals](http://localhost:5173/savings) to allocate funds and check emergency coverage. [Loans & EMI](http://localhost:5173/loans) supports existing loan tracking, a read-only calculator and linked payments. Read [planning rules and QA](docs/PHASE5A.md) before entering data.

 After [identity and onboarding](docs/IDENTITY.md), create [Accounts](http://localhost:5173/accounts), enter [Transactions](http://localhost:5173/transactions) manually or review an [optional CSV](http://localhost:5173/imports). Open the [Dashboard](http://localhost:5173/dashboard) and [Analytics](http://localhost:5173/analytics) to reconcile totals and explore activity. See the [ledger](docs/LEDGER.md) and [reporting and import guide](docs/PHASE4.md). Use synthetic records until release checks pass.

## Run locally on Windows

Use Python 3.13.5 with the Windows Python launcher, Node.js 24 and npm. Local checks used Node 24.24.0 and npm 11.21.3. Configure the ignored environment files below for identity and PostgreSQL. Start two PowerShell terminals at the repository root.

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
- [Swagger UI](http://127.0.0.1:8000/docs) and [OpenAPI schema](http://127.0.0.1:8000/openapi.json) list service, identity, ledger, analytics and import routes. The import request is size-limited while streaming. See [its JSON contract](docs/PHASE4.md).

### Frontend

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open [SpendWise](http://localhost:5173/) or [service status](http://localhost:5173/status). Select your initials to open [My Profile](http://localhost:5173/profile), [Account & Security](http://localhost:5173/account/security), [Settings](http://localhost:5173/settings) or sign out. Skip installation on subsequent starts with unchanged dependencies. Stop each server with Ctrl+C.

### Configuration

For a fresh checkout copy the [backend example](backend/.env.example) and [frontend example](frontend/.env.example) to `.env` in their respective directories, edit locally and restart. Never overwrite existing credentials. Never put secrets in Vite variables. The browser receives every exposed `VITE_*` value.

- `VITE_API_URL` includes `/api/v1`. Set `CORS_ORIGINS` to a JSON array of exact frontend origins. Outside development, no origins are allowed by default.
- Set `DATABASE_URL` to the intended Neon PostgreSQL URL with TLS. From backend with the virtual environment active run `python -m alembic current`, `python -m alembic upgrade head` and `python -m alembic check`. Confirm head `0008_budgets`. Stress scenarios and purchase scenarios use separate owner-scoped tables. Apply before restarting the API.
- If the default resolver refuses Neon lookups, set `NEON_DNS_RESOLVER` in the ignored backend environment file to a trusted DNS resolver hostname reachable over IPv4. Each new Neon connection queries that resolver for the endpoint, preserves its hostname for TLS verification and uses the configured CA bundle or certifi. Lookup failure stops the connection. Leave this optional setting empty to use normal system DNS. Restart the backend after changes and check for shell environment overrides.
- Configure `FIREBASE_PROJECT_ID` and an absolute `GOOGLE_APPLICATION_CREDENTIALS` path outside the repository. Provide the matching Firebase public web configuration in the frontend. Enable Email/Password and Google and authorize localhost. FCM remains unused. Leave the optional synthetic Gemini demo disabled for normal use.

### Verification

From backend with the virtual environment active, run `python -m pip check`, `python -m pytest -q` and `python -m alembic heads`. From frontend, run `npm.cmd run lint`, `npm.cmd test`, `npm.cmd run typecheck` and `npm.cmd run build`. The build includes type checking.

With both servers running on the default ports, run `node tests/browser.cjs` from the root with Chrome installed and Playwright resolvable by Node. The local check used Playwright 1.62.1 via `NODE_PATH`. It checks real HTTP traffic, themes, three viewport sizes, keyboard navigation and offline recovery. GitHub Actions runs on pushes, pull requests and manual dispatch. Its credential-free checks cover lint, tests, type checking and build. Run the isolated Neon and Auth emulator suites separately as described in [identity verification](docs/IDENTITY.md).

New and reset passwords use 8–128 characters with no required character types. To check persistence, save a draft, reload and sign back in. Complete onboarding, choose **My Profile** in the account menu, save an edit, then repeat the reload and login checks.

## Planned experience

- Enter transactions manually or map columns from a CSV. Review duplicates before importing.
- Explore INR balances, income and spending on a responsive [dashboard](docs/design/SpendWise.png) in light or dark mode.
- Test purchases and financial stress scenarios without changing actual records. Try the same workflows with isolated synthetic data.
- External AI processing of real accounts remains deferred.

The [roadmap](docs/ROADMAP.md) covers all 44 features and the proposed MVP checks.

## Architecture and planned stack

The feature-based web client calls REST endpoints under `/api/v1`. The backend is a domain-oriented modular monolith. Following pragmatic Clean Architecture, domain logic stays independent of storage and external providers. Application services coordinate writes through injected repositories. Background work runs selectively after commit.

| Area | Choices |
| --- | --- |
| Web | Node.js 24, React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Lucide, Plotly |
| API and data | Python 3.13, FastAPI, Pydantic, SQLAlchemy, PostgreSQL, Alembic |
| Identity and messaging | Firebase Authentication and Firebase Cloud Messaging |
| Analysis | Pandas, NumPy, Scikit-learn, Statsmodels and separate Power BI reporting |
| Assistant | Local routing with validated backend functions and deterministic financial calculations. Gemini is limited to an isolated synthetic demo. |
| Verification | Pytest, Postman, Selenium and GitHub Actions |
| Hosting targets | Vercel for web, Render for API and Neon for PostgreSQL, conditional on free-tier availability |

The foundation dependencies are locked in [package-lock.json](frontend/package-lock.json) and [requirements.txt](backend/requirements.txt). The frontend uses local shadcn/ui-style primitives and configuration. The Python backend separates API handling, health checks and database infrastructure. Business domains will be added with their approved features. Docker remains deferred.

## Requirements

Read the original [PRD v2.0](docs/SpendWise_PRD.docx) and [SRS v4.0](docs/SpendWise_SRS.pdf) with the [approved decisions](docs/DECISIONS.md). The decisions identify specific overrides. See [development guidelines](AGENTS.md) for implementation rules.
