# Phase 8 · Financial assistant (F36)

## Running locally

Follow the [project setup](../README.md) for Firebase, PostgreSQL and the two development servers. Start FastAPI from backend with `python -m uvicorn app.main:app --no-access-log` and Vite from frontend with `npm run dev`. Sign in with a verified account, finish onboarding and open [AI Assistant](http://localhost:5173/assistant). No migration, model installation, external AI key or billing is required.

The provider indicator says **Local rules**. Local means processing by SpendWise's backend, which still needs network access to Firebase and Neon. English rules recognize a bounded set of questions. The default mode has no language model. Optional loopback intent recovery is described below. Ollama was absent and roughly 2.5 GiB of RAM was free during QA. No weights or system software were installed.

## Tool selection and financial responsibility

1. The lazy-loaded React page sends the current question and an optional context handle. FastAPI verifies Firebase identity, email verification and revocation. The ledger repository checks ownership against the profile and supplies its time zone.
2. The provider interface in `backend/app/assistant/providers.py` returns a typed call or a safe explanation. Local parsing normalizes wording, amounts, dates and follow-ups. Pydantic rejects unknown fields and limits argument ranges. The client cannot specify an owner, provider, SQL statement or tool.
3. The orchestrator selects one of 26 registered entry points and runs a bounded plan across the required domain services. The adapters reuse the same domain services as the linked screens. A PostgreSQL repeatable-read, read-only transaction prevents accidental writes. Assistant queries skip ledger defaults, notification reconciliation and unnecessary recent descriptions.
4. Deterministic templates label recorded facts, calculations, forecasts, simulations, clarification, guidance and education. Validated items carry decimal strings, units, source and a fixed internal path. Optional assumptions accompany the lead answer and supporting figures. The client uses existing INR formatting, escaped React text, accessible tables and optional Plotly charts. Values unavailable from the source stay unavailable.

| Tools | Useful questions and interpretation |
| --- | --- |
| summary, balances, income, expenses, category, cashflow, rate, compare | “How much did I earn yesterday?” “Show spending by category.” “Compare November and December spending.” Analytics supplies balances, net spending, cash movements and economic surplus. A rate needs positive income. Comparisons describe changes in recorded amounts without claiming a cause. |
| transactions | “Find transactions for lunch last month.” An owner-filtered, escaped description search returns up to ten posted amounts, dates, kinds and categories. Descriptions never become instructions. |
| budget, overspending | “Which categories are overspent?” Check one monthly plan including category limits and refunds. |
| bills, obligations | “What bills are due next month?” “Show upcoming payments.” The forecast scheduler excludes handled occurrences and includes loan instalments for obligations. Without a period the window runs from today through the corresponding day next month. |
| goals, reserve, loans, repayment | “When will I complete my savings goal?” “How much do I owe?” Planning supplies remaining targets, dates, funded reserve and coverage, loan principal and remaining schedules. Card debt is separate. |
| emi, purchase, finance | “Calculate EMI for 5 lakhs at 9 percent for 5 years.” “Can I afford a laptop worth ₹1,00,000?” Follow with “What if I pay ₹20,000 upfront?”, “What about 12 months at 10 percent?” and “Compare that with full cash.” The loan calculator and purchase simulator use annual rates. Purchases use today's date, pooled funds, no extra fees and the simulator's default horizon. Missing estimates require the simulator. |
| stress | “What if my salary decreases by 30 percent?” Supply the duration in months. Job loss models loss of baseline income starting today without replacement. Use the Stress Test for a specific income source or other assumptions. |
| forecast, income_forecast, savings_forecast, risk, anomalies | “Predict my income.” “Show my financial forecast for the next six months.” “Which transactions look unusual?” Phase 7 supplies the next one, three or six full months, projected savings capacity, risk gaps and review flags. Three months is the default horizon. Sparse history can leave gaps. Flags merit review and do not establish fraud. |

Decimal arithmetic remains in the ledger, analytics, budget, planning, purchase, stress and forecast engines. Internal transfers, card settlement, loan principal, interest, savings allocations, refunds and scheduled commitments follow those engines. Never add separate card balances, upcoming instalments or overlapping projected gaps together as new expenses. A proposed change opens the relevant application screen for the user to review.

Supported amounts include Indian grouping, plain INR, thousands (k), lakhs and crores. Historical activity defaults to this month through today. Weeks start on Monday. Last month and the previous three or six months use closed calendar months. Named months without years refer to the most recent occurrence. Next financial year runs April through March. Dates display as DD/MM/YYYY. Use existing category and account names, one request per turn and explicit units. Unsupported wording, aliases and complex compound requests can be misclassified. Check the scope and source before relying on a result.

## API and retention

- `POST /api/v1/assistant` accepts JSON such as `{"message":"Show my cash flow this month"}` with an optional 32-character `context`. Use the previous response's handle for follow-ups. Verified bearer authentication is required. Responses contain `kind`, `provider`, `tool`, `text`, `source`, `path`, `items`, `follow` and `context`. At most 36 items are shown. No free-form model output is rendered.
- `DELETE /api/v1/assistant/{key}` forgets the matching context. New conversation and Clear both cancel pending client requests, discard the visible history and request this deletion. Stop cancels the browser wait. A server read already in progress may finish. Retry is manual and rate limited.
- The UI retains at most 20 turns in component memory. Navigation, refresh or sign-out discards the transcript. Copy explicitly writes to the OS clipboard. There is no transcript table, browser storage or persistent chat history.
- A bounded in-memory cache holds up to 2,048 last calls including relevant normalized query text or simulation inputs. It stores no result rows. Handles are random and bound to UID plus a digest of the bearer header. Successful follow-ups rotate handles. A handle expires after 20 minutes and expired entries are purged on subsequent requests. Token refresh, lost responses, eviction, server restart or switching workers can require a new conversation. Rate and context state are process-local.
- Questions are limited to 600 characters and 30 requests per owner per minute. PostgreSQL statements time out after five seconds and the route limits waiting for a tool to 15 seconds. Missing credentials return 401, unverified access 403, unknown or expired context 409, invalid input 422, throttling 429, unavailable storage 503 and tool timeout 504. Client timeouts are 20 seconds. No automatic retry loop.
- Keep identifiers, secrets and links out of questions. Pattern checks block common sensitive strings and redact matching labels but cannot classify all private text. Do not log request bodies, credentials or context URLs. Treat all content as sensitive. The assistant has no code execution or general query facility. Investment, tax and legal advice is outside scope.

## Optional external demonstration

Normal operation leaves `GEMINI_SYNTHETIC_DEMO` false and needs no `GEMINI_API_KEY`. Authenticated traffic stays with the rule engine and, only if configured, a local Ollama instance. Even configuring a key cannot route account traffic to Google.

For an eligible developer only, the isolated development CLI `python -m app.assistant.providers` can test tool selection with a fixed synthetic spending fixture. It requires development mode, explicit demo opt-in and a backend-only key for an eligible free-tier project. Keep billing off. Review the [Gemini API terms](https://ai.google.dev/gemini-api/terms) before use, including age, professional use, region and unpaid data restrictions. Do not run where paid service is required. Never send personal, confidential or sensitive information.

The demo uses [Gemini 3.1 Flash-Lite](https://ai.google.dev/gemini-api/docs/models) with standard text [pricing and availability](https://ai.google.dev/gemini-api/docs/pricing) and [function calling](https://ai.google.dev/gemini-api/docs/function-calling). Only two fixed synthetic questions and two argument-free function declarations are available. There is no authenticated demo route, database connection, tool execution or result upload. Unexpected selections, extra arguments, timeouts and missing credentials fall back to local rules. Tests use mock HTTP only. No live Gemini performance or availability was verified.

## Verification

Run Pytest from backend with the existing opt-in isolated Neon fixtures. The assistant tests use disposable schemas, compare every table before and after all 26 calls, check cross-user and token isolation, and compare responses with planning and forecast services. The Playwright identity suite uses the Firebase Auth emulator and a disposable Neon schema. Run frontend tests, lint and build from frontend and Ruff from the project root.

### Initial QA results before conversational refinements

- Full backend run passed 168 tests. The unrelated opt-in Phase 4 load measurement was skipped. After the last argument and query refinements, all 34 targeted assistant and analytics tests passed. Every synthetic table matched its pre-conversation snapshot.
- The final targeted run measured 35.627 seconds for 26 sequential local assistant API requests across the 26 tool routes, or 1.37 seconds on average. These include Neon access with a synthetic identity override and exclude browser and live Firebase latency. One mocked Gemini HTTP selection took 0.98 ms. This only measures the adapter and mock.
- All 51 Vitest tests passed. Both Playwright suites passed, including the assistant follow-up, forecast chart, retry after an intercepted network failure, clear, read-only action guidance, light and dark modes and 375, 768 and 1440 pixel widths. The initial browser run exposed a missing stored-alert variable in the ordinary budget workspace. Restoring it fixed the page and the complete rerun passed.
- ESLint, TypeScript, Ruff, pip check and the production build passed. Vite warned about a 502.26 kB minified main bundle. The assistant is a separate lazy route. npm audit and pip-audit found no known vulnerabilities in the checked dependencies. The credential pattern scan found no matches and both real environment files remain ignored.
- Neon returned SELECT 1 over verified TLS. Alembic reported 0008_budgets at head with no pending operations. No production migration or financial record edit was needed.


## Conversational refinement

The first parser treated the preposition in “based on” as a category request, routed payment choices to scheduled obligations and rejected future dates before reaching the stress engine. Objective recognition now precedes ordinary topic routing after the safety checks. Structured slots keep a purchase or disruption across turns. A single request cannot trigger a recursive tool loop.

- Savings opportunities use up to two ledger periods, one forecast snapshot, a one-month capacity forecast and one read-only budget report. The snapshot includes goals, debt and reserve status. Recorded economic surplus differs from forward savings capacity. The illustrative 10% reduction applies only to the largest positive discretionary category. A user-provided reduction uses the named category's net expense with Decimal rounding. Essential and unclassified spending are excluded from suggestions.
- Spending leaders, ties and increases appear before evidence. A matched prior period is required to explain increases. Recorded differences do not establish why someone made a purchase.
- Purchase comparisons show contract costs, processing fees, interest, liquidity, EMI, remaining surplus after goals and reserve and funding gaps. The existing simulator supplies risk assessments and goal warnings. Ask which method costs less or which is better after entering terms. If baseline estimates are missing, only contract arithmetic is available. Unspecified processing charges are excluded.
- A stress plan can combine one income disruption, one medical or unexpected expense and an additional monthly EMI. Use a common start and recurring duration. Give separate amounts in distinct clauses. Tomorrow uses the profile date plus one day, next month starts on the first, and explicit dates accept DD/MM/YYYY or ISO. The engine applies recurring events to the anniversary cycle containing the start. One-off costs retain their date. Runway begins today. Open-ended job loss runs to a maximum of 120 cycles. A funded projection cannot guarantee funding beyond its end.
- Goal matching uses active names. Ambiguous matches require clarification. Existing allocations stay protected. Future contributions draw on available unrestricted funds. Phase 5C now exposes the first missed contribution cycle for each affected goal without changing its allocation arithmetic. The assistant distinguishes that boundary from the first unpaid obligation and reports recovery only when supported. More complex events, distinct start dates and custom financing belong in Decision Lab.

### Optional local inference

Leave `OLLAMA_MODEL` blank for the default rules. This computer has an Intel Core i5-1135G7 (4 cores, 8 logical processors), integrated Iris Xe, 15.73 GiB visible RAM, about 2.60 GiB free at inspection and 93.4 GiB free disk. Treat graphics memory as shared. CPU testing with a small quantized model is plausible, with limited memory headroom.

After explicit installation approval, use [Ollama for Windows](https://docs.ollama.com/windows), which requires at least 4 GB for binaries. The supported tags are [qwen2.5:0.5b](https://ollama.com/library/qwen2.5:0.5b) (398 MB) and [qwen2.5:1.5b](https://ollama.com/library/qwen2.5:1.5b) (986 MB). Rough planning allowances are 1–2 GiB and 2–3 GiB additional RAM respectively, depending on runtime and context. These are estimates. Start with the smaller model. Install the chosen weights locally, keep the service on loopback, set the backend variable to its tag and restart the API. A deployed backend would need its own runtime, memory and weights. It cannot use a visitor's computer through server loopback. Leave disabled on constrained hosting.

Only unresolved, nonnumeric questions eligible for intent recovery reach the optional local process. It receives the current text, never the transcript, database rows or token. Treat the local runtime as trusted and private. [Ollama structured output](https://docs.ollama.com/capabilities/structured-outputs) selects a narrow read-only intent, verbatim period/category and explanation style. Validated templates provide conversational explanations. Generated prose, prices, rates and arbitrary arguments cannot reach financial tools. The client uses loopback only, a four-second HTTP timeout, no redirects, no proxy and no automatic model download. Invalid output or timeout retains the local clarification. Ollama was absent. Only mocked provider tests ran. Gemini remains synthetic-only.

### Refinement verification

- 39 varied question cases and five scenario tests passed, including the reported wording, new paraphrases, joint shocks, named goals, dates, conditional comparisons and mock provider failures. The initial new suite had 43 passes and one failure caused by treating an existing EMI as new financing. The corrected suite passed 44/44.
- 135 backend tests passed across assistant, conversations, purchases, stress and forecasts. The overlapping final assistant rerun passed 77/77, including table snapshots, identity isolation and comparison against actual domain outputs in a disposable Neon schema. The 26 baseline calls took 37.06 seconds in that run. No schema migration was required.
- Both Playwright suites passed including responsive assistant flows, payment follow-ups, savings insights and both themes. Subsequent detail rendering tests caught a blank unavailable figure. After correction 53/53 frontend tests passed. TypeScript, production build, ESLint, Ruff and dependency audits passed. Vite warned about the 502.26 kB main bundle. No live LLM inference was measured.

## Release refinements

The deterministic assistant is operational across 26 registered tools. Live LLM inference remains unverified. No model is installed or required. Ollama stays opt-in and Gemini is confined to fixed synthetic development fixtures.

Answers lead with the result. Historical changes use the chronological difference between net amounts and identify increases, decreases and unchanged spending. Missing history does not imply zero. Open **Calculations and assumptions** for period boundaries, scenario inputs, funding details, peak arrears and recovery. An immediate runway question shows full spending runway and the first projected shortfall, the number of complete cycles before an essential gap, debt pressure and the first missed contribution. Both goal protection interpretations are reported without asking the user to pick one again.

### How the figures reconcile

- Historical essentials sum classified ledger activity in the selected period. Stress uses recurring estimates from the last three closed months where classification and coverage allow, otherwise the profile estimate. An explicit reserve plan estimate takes precedence. The response identifies the selected source.
- Recorded EMI describes recurring loan payments. Actual cycle obligations use the dated schedule plus only the portion of mandatory debt above tracked payments. One-off card settlement and additional simulated instalments are shown separately.
- Economic surplus subtracts net expenses from recorded income. Principal repayments affect cash flow. Forecast capacity uses projected income less modeled outflows including scheduled bills and full loan instalments, with a floor of zero before goal allocations.
- Unrestricted funds exclude existing goal allocations and funded emergency reserves. The runway can include reserve draws. Peak unpaid obligations accumulated over the projection are distinct from the first shortfall. Neither a missed contribution nor an estimated late completion authorizes releasing existing savings.

### Goal date regression

The saved target is a calendar date. Planning calculates a separate estimate by advancing the profile-local current date by the remaining number of monthly contributions, clamping to month end when needed. Forecast and stress use that same planned estimate and distinguish their own scenario-dependent completion dates. A synthetic laptop goal with six contributions remaining and a 30/06/2027 deadline projects to 30/06/2027 from 31/12/2026 and 01/07/2027 from 01/01/2027. The target remains 30/06/2027. The previous stress label obscured the distinction. No timezone correction or financial record update was needed.

### Release verification

The full backend run passed 213 tests and skipped the opt-in load measurement. The subsequent targeted run passed 79 assistant and conversation tests, including the additional debt and reserve reconciliation regression. These counts overlap. Both Playwright suites and all 54 frontend tests passed. Ruff, ESLint, TypeScript, pip check and the production build passed. The main bundle size warning remains. Dependency audits found no known vulnerabilities. The credential scan flagged no paths. Neon passed verified TLS and SELECT 1. Alembic remained at 0008_budgets with no pending operations. Tests used isolated synthetic records.
