# SpendWise roadmap

The [PRD](SpendWise_PRD.docx) and [SRS](SpendWise_SRS.pdf) define 44 features. The tables preserve their IDs, priorities and direct dependencies. The delivery phases below are proposed implementation batches, separate from the five product phases. Apply the [approved decisions](DECISIONS.md) throughout.

## Phase 0 — Preparation

The baseline and technical decisions are documented. All 44 features remain in scope.

## Phase 1 — Application foundation

Verified locally with Python 3.13.5 and Node.js 24.24.0. The responsive shell connects to the public FastAPI health route. Light and dark themes, navigation, offline recovery, unit tests, type checks and the production build passed. Alembic configuration is present without schema revisions. No live database, authentication, deployment or financial feature has been verified.

## Phase 2 — Authentication and onboarding

F02–F05 now have registration, email verification, login, logout, recovery, dated onboarding drafts and profile editing. The [identity verification record](IDENTITY.md) distinguishes emulator tests, live Neon checks and owner-confirmed email and Google sign-in flows. Profile persistence has automated coverage across reload and reauthentication. Account linking remains a separate manual check. No other feature is closed by this phase.

The product batches below retain their original planning labels. Phase 2 covers only the authorized identity and onboarding subset. The full landing page, privacy controls, deletion and later financial modules remain pending.

## Phase 3 — Financial Core

The requested implementation sequence covers F06–F09 and their manual categories, paired transfers and linked refunds. [Local and Neon verification](LEDGER.md) tracks acceptance. F15, F16, imports, planning, AI and other later work remain separate. The proposed release batches below retain their original labels and all 44 feature IDs.

## Phase 5C — Financial stress testing and recovery planning

[Stress testing](PHASE5C.md) covers F28 and stress variants of F29. The authenticated Decision Lab compares normal finances, shocks and adjusted plans. Recovery, protected savings, deficits and payment gaps use dated deterministic calculations. The primary visual and job-loss workflows were manually reviewed. Runway, arrears and recovery labels distinguish fully funded projections from observed shortfalls.

## Phase 5B — Intelligent Purchase Simulator

[Decision Lab](PHASE5B.md) implements the purchase assessment, payment comparison and projected purchase date in F25–F27. Saving purchase variants is a subset of F29. Phase 5C extends this with F28 and stress comparisons. Gemini remains pending. The simulator distinguishes dated liquidity from repayment sustainability and explains projected deficits, reserve requirements and goal funding in the monthly projection.

## Phase 5A — Savings, goals, loans and emergency coverage

The owner requested the planning capabilities of F15 and F21–F23 after checkpoint 10c5967. [Implementation and acceptance notes](PHASE5A.md) cover earmarks, partial payments, repayment schedules and emergency coverage. The historical batches and original feature IDs below remain intact. Purchase simulations, stress tests and Gemini are outside this change.

## Phase 4 — Dashboard, analytics and optional CSV

The owner-requested development sequence includes ledger-based F16–F18, generic CSV intake and review for F10–F12, category mapping, safe retries of skipped rows, daily heatmaps and factual comparisons. See [formulas, API contracts, limits and QA](PHASE4.md). The original planning tables below preserve F01–F44. Broader dependencies such as F13 merchant rules, F15 loan schedules, F34 anomaly detection and F35 personalized recommendations remain separate. Technical checks are available on the service status page.

## Proposed MVP — Phases 1–4

Deliver a manual ledger first. Include the loan, savings, goal and reserve inputs needed by F16, F25 and F28 before building simulations. Capture explicit zero commitments where applicable and distinguish unknown values. A partial implementation does not close a feature. Complete landing-page demo navigation when F42 is available.

### Phase 1 — Identity and privacy

| ID | Feature | PRD priority | Requires |
| --- | --- | --- | --- |
| F01 | Landing Page | P0 | None |
| F02 | User Registration | P0 | F01 |
| F03 | User Login and Logout | P0 | F02 |
| F04 | Financial Onboarding | P0 | F03 |
| F05 | User Profile | P0 | F03 |
| F43 | Privacy and Account Settings | P0 | F03 |
| F44 | Account and Data Deletion | P0 | F03, F43 |

### Phase 2 — Manual ledger and commitments

| ID | Feature | PRD priority | Requires |
| --- | --- | --- | --- |
| F06 | Account Management | P0 | F03, F04 |
| F07 | Income Tracking | P0 | F06 |
| F08 | Expense Tracking | P0 | F06 |
| F09 | Transaction Management | P0 | F07, F08 |
| F15 | Loan and EMI Tracking | P0 | F04, F06 |
| F21 | Savings Management | P0 | F06, F09 |
| F22 | Financial Goal Management | P0 | F21 |
| F23 | Emergency Fund Management | P0 | F04, F21 |

### Phase 3 — Dashboard and optional CSV

| ID | Feature | PRD priority | Requires |
| --- | --- | --- | --- |
| F16 | Financial Dashboard | P0 | F09, F15 |
| F11 | Data Cleaning and Validation | P0 | F06 |
| F12 | Duplicate Detection | P0 | F11 |
| F13 | Automatic Categorization | P0 | F11 |
| F10 | Bank Statement Import | P0 | F09, F11, F12, F13 |

### Phase 4 — Simulations and demo

| ID | Feature | PRD priority | Requires |
| --- | --- | --- | --- |
| F25 | Intelligent Purchase Simulator | P0 | F15, F21, F22, F23 |
| F28 | Financial Stress Testing | P0 | F15, F23 |
| F42 | Demo Mode | P0 | F16, F25, F28 |

## Subsequent releases — Phases 5–7

Expand planning after the core checks pass. Gate Gemini on tool authorization and fallback tests. Require sufficient history and documented backtesting before making forecast claims. Keep Power BI separate and synthetic-only.

### Phase 5 — Planning and explanations

| ID | Feature | PRD priority | Requires |
| --- | --- | --- | --- |
| F17 | Income and Expense Analysis | P0 | F09 |
| F18 | Spending Pattern Analysis | P0 | F09, F13 |
| F19 | Budget Management | P0 | F09, F13 |
| F24 | Financial Health Indicators | P0 | F15, F17, F21 |
| F26 | EMI vs Full Payment Simulator | P0 | F25 |
| F27 | Affordable Purchase Date Prediction | P0 | F25, F26 |
| F29 | What-If Scenario Analysis | P0 | F25, F28 |
| F36 | Explainable AI Financial Assistant | P0 | F03, F25, F28 |

### Phase 6 — Budgets, recurring expenses and in-app alerts

[Phase 6 implementation](PHASE6.md) brings together F19, F14, F20 and the in-app portion of F37. The tables retain the original IDs, priorities and dependencies for traceability. F38 through F41 remain deferred. The spending pace estimate is deterministic. Forecasting and detection under F30 through F34 were deferred to Phase 7.

| ID | Feature | PRD priority | Requires |
| --- | --- | --- | --- |
| F14 | Recurring Transaction Tracking | P1 | F09 |
| F20 | Budget Alerts | P1 | F19 |
| F38 | Monthly Financial Reports | P1 | F16, F17 |
| F39 | Historical Financial Comparison | P1 | F17, F38 |
| F40 | Report Export | P1 | F38 |
| F41 | Power BI Dashboard | P1 | F38 |

### Phase 7 — Forecasts and notifications

[Phase 7](PHASE7.md) implements F30 and F31, projected budget and cash risks (F32 and F33), anomaly review (F34) and ranked metric comparisons (F35). Forecast warnings appear under Analytics. F30 compares models from four closed months, while the six-month threshold applies to comparing two three-month averages. F31 exposes the monthly income, expense, bill and EMI breakdown alongside opening and closing cash. The Phase 6 notification centre (F37) remains dedicated to current activity and scheduled reminders. The original IDs and dependencies below are preserved. Reports, AI integration and external delivery remain deferred.

| ID | Feature | PRD priority | Requires |
| --- | --- | --- | --- |
| F30 | Expense Forecasting | P1 | F18 |
| F31 | Cash Flow Forecasting | P1 | F15, F21, F30 |
| F32 | Predictive Budget Alerts | P1 | F19, F30 |
| F33 | Financial Risk Detection | P1 | F23, F31 |
| F34 | Spending Anomaly Detection | P1 | F18 |
| F35 | Personalized Financial Insights | P1 | F24, F33, F34 |
| F37 | Notification Center | P1 | F20, F32, F33, F34 |

### Phase 8 - Conversational financial assistant

[Phase 9](PHASE9.md) implements F38 monthly and custom reports, F39 calendar-aware comparisons with percentage-point changes and F40 authenticated A4 PDF and analysis-ready CSV exports. Summary reports reconcile economic and liquid movements. F41 Power BI remains separate.

[Phase 8](PHASE8.md) implements the read-only assistant in F36 at the owner's requested checkpoint. All 26 financial tools remain available. Responses now distinguish saved goal deadlines from completion estimates and show the first missed contribution separately from funding shortfalls. The original dependency table remains above. Authenticated conversations run locally on the backend with deterministic routing and financial tools. Deterministic processing is operational. Live LLM inference is unverified. Ollama is optional and disabled by default. Gemini function selection is restricted to a separate synthetic development demo. Reports and external processing of personal data remain deferred.

## Proposed MVP acceptance checks

- [ ] Register, verify, sign in, onboard and sign out with Firebase. Reject invalid tokens and deny cross-owner reads and writes. Test deletion, session revocation and prevention of writes after deletion.
- [ ] Create, edit and delete manual INR records without importing a file. Reconcile balances against SRS §22 fixtures. A ₹3,000 purchase plus ₹200 interest less a ₹500 linked refund yields ₹2,700 expense. Transfers, savings allocations and card repayments add no duplicate expense. Failed paired transfers roll back.
- [x] Map generic CSV headers, preview invalid rows and duplicates, and confirm only accepted rows. Retrying confirmation creates no extra records. Cancel without ledger changes and discard raw uploads.
- [ ] Reconcile dashboard totals with the ledger on mobile, tablet and desktop in both approved themes. Check Indian grouping, DD/MM/YYYY, keyboard navigation, chart alternatives and empty/error states.
- [x] Run purchase and income-loss scenarios against dated fixtures. Verify remaining balances, reserve impact and first shortfall. Block incomplete inputs and compare records before and after to prove simulations make no writes.
- [ ] Reach a clearly labeled synthetic demo from the landing page. Verify isolation from real records and exercise core workflows with AI unavailable.
- [x] Pass financial unit tests, PostgreSQL integration tests and end-to-end journeys. Record performance against the proposed SRS NFR-01 targets of dashboard p95 under 3 seconds at 10 concurrent users with 5,000 transactions each and 5,000 CSV rows within 60 seconds. [Measurements](PHASE4.md) separate the first request wave from warm samples. A sleeping-compute restart remains unmeasured.
- [ ] Before real-data release, document verified retention, deletion, backup and restore behavior. Review unresolved failures and obtain release approval.
