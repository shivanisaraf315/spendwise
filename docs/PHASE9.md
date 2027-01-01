# Phase 9 · Financial reports

Open **Reports** after onboarding. The report workspace loads on demand. Its filters and preview live in memory. Saving a file creates a local copy that may contain sensitive descriptions. Keep it private and remove it from shared devices.

## What each section measures

| Report | Scope |
| --- | --- |
| Financial summary | Activity, comparison, highlights and historical account balances. An all-account report through today also shows supported net worth. |
| Income and expenses | Sources, category shares, monthly trends, classification and largest postings. Only observed months appear. |
| Transaction statement | Chronological posting rows, transfer direction, refund references, loan splits and account running balances. No inferred payment method. |
| Budget performance | Whole months touching the range, all accounts. Includes limits, actuals, overages, unbudgeted spending, status and prior spending. |
| Savings and goals | Current allocations, remaining target, monthly plan, original date, estimated completion and emergency coverage. |
| Loans and EMI | Current principal, payments, interest, remaining term and available amortization. Unknown rates limit projections. |
| Financial position | Current active accounts, liquid savings, card and loan obligations, supported assets and net worth. |
| Forecast and financial risk | Next one, three or six full months. Uses Phase 7 estimates, budget warnings, goal dates, reserve coverage and historical model errors. Projections are uncertain and separate from postings. |
| Custom | Combine any of the eight sections. Account, type and category selections narrow only recorded activity. Goal and loan status applies only to those lists. |

Calendar presets include today in the profile time zone. Rolling periods include the current month. Indian financial years begin 1 April. Complete months, calendar quarters, calendar years and Indian financial years use the preceding complete period even when lengths differ. December 2026 compares with 1 to 30 November 2026. Other custom selections compare with the immediately preceding equal number of days. Incomplete presets compare through the corresponding elapsed calendar day, capped at the earlier month end. Users can override both comparison dates. Percentage change divides the difference by the absolute earlier value. A missing baseline or zero divisor yields unavailable. For positive incomes, savings-rate differences subtract unrounded Decimal rates in percentage points. Relative change divides that difference by the absolute prior rate. Only presentation rounds to two places. A prior zero rate permits a point difference but no relative change. The synthetic 62.00% to 59.09% change is -2.91 pp and -4.69% relative. CSV retains numeric cells with units in headers.

## Accounting

The ledger engine calculates Decimal totals before paging. Gross economic expenses exclude principal and include paid interest. Linked refunds reduce expenses on their posting date. Economic surplus equals income less net expenses. Savings rate divides surplus by income. Net cash flow sums signed movements of selected liquid accounts. Internal transfers cancel across both sides. A card payment reduces cash and debt without a second expense. Allocations and reserve designations earmark existing funds. Recurring transactions count only when recorded. Hypothetical scenarios never enter the ledger.

The Surplus to cash flow table applies the same ledger calculation to each group of matching postings. Each adjustment equals signed liquid movement less economic contribution. The adjustments plus surplus equal filtered cash flow. Card charges affect economic spending before repayment. A transfer to settle the card affects cash only. The loan line discloses principal separately from interest. The whole-account movement less filtered cash flow identifies movements outside the filters only when both endpoints are supported. No cause is inferred from the size of a difference.

An unfiltered single month can include its recorded budget. Summary bars compare income and net expenses, savings rates and available budget utilization. Negative values remain in the tables. The category ranking shows up to five positive net amounts. Its first row uses aggregate category spending, including applicable refunds.

Opening is the preceding close. Each account starts at its saved end-of-day anchor. Earlier balances are unavailable. All subsequent movements update balances, including postings hidden by activity filters. A transfer appears once, showing the source balance when both accounts are selected. Same-day ties use creation time then a stable key. Dashboard position subtracts signed card balances from eligible cash. Supported net worth also subtracts outstanding loans. Historical loan balances and other asset valuations are unavailable. Current plans always carry a separate snapshot date.

The December synthetic fixture reconciles ₹55,000 income and ₹23,000 gross spending with ₹500 refunded. Net expenses are ₹22,500, surplus ₹32,500 and savings rate 59.09%. The ₹5,000 transfer cancels. ₹1,000 principal lowers cash flow to ₹31,500. Spending uses 90% of ₹25,000 and leaves ₹2,500.

## Delivery and privacy

- GET `/api/v1/reports/options` returns owner-scoped selectors and today. POST `/api/v1/reports/preview` validates sections, date and filter choices and returns up to 50 rows per table, full totals and a version digest.
- POST `/api/v1/reports/pdf` and `/api/v1/reports/csv` rebuild the report with the same options and version. A content mismatch returns 409. Filter edits clear the preview. Each request verifies Firebase identity and ownership independently and uses a read-only repeatable-read transaction. No report storage, public URL, external generation, AI call or migration is required.
- ReportLab draws A4 text and vector charts locally with embedded Inter-derived static fonts under the bundled OFL. The extended Latin, Greek and Cyrillic subsets include ₹. Other scripts and emoji may lack glyphs. Prefer CSV for full Unicode. PDF charts show up to five positive values. Tables carry all rows. Print PDF opens the browser reader, subject to popup settings.
- CSV uses UTF-8 with BOM, ISO dates, decimal numbers, quoted multiline fields and a leading apostrophe on risky formula-like text. Statement CSV is a single header and data rows. Other exports contain named tables. Blank cells indicate unavailable data.
- The server bounds processing to three concurrent builds per worker, 25,000 active owner postings, 30,000 output rows, 30 selected accounts or categories each and 1,827 days per range. Exports are buffered in memory. A narrower date range does not bypass the owner cap. No public schema changes. The existing dashboard and importer have no new report queries.
- Dependency review found Pillow 13.0.0 advisory CVE-2026-137940 with no fixed release listed. ReportLab requires Pillow. This path accepts no image input and uses no ImageMath operations. The [GitHub advisory](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) covers versions through 13.0.0. On 1 January 2027 [PyPI](https://pypi.org/project/pillow/) still listed 13.0.0 as latest. The pinned ReportLab requires Pillow >=13.0.0. Downgrading would conflict with the renderer and remain affected. Replacing the renderer would require revalidating layout and font handling. The request schema rejects extra fields, drawing uses literal text and vector shapes, and a regression checks for image-free PDF pages. No affected image arithmetic is reachable through these report endpoints. The Python audit remains red. Hold production deployment pending a patched release or explicit risk review. No exception was added.

## Measurement

Single synthetic statement run per size using HTTPX against FastAPI, an isolated Neon schema and a Windows test process. Time includes validation, database reads, serialization and generation. Each download rebuilds the report. Working set is sampled before preview and after CSV, not peak memory. The test parses all CSV rows. These observations are not latency guarantees.

| Rows | Preview s / bytes | PDF s / bytes | CSV s / bytes | Working set MiB |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 0.931 / 6,547 | 0.951 / 35,373 | 0.863 / 8,913 | 129.3 to 129.6 |
| 1,000 | 1.099 / 6,549 | 2.284 / 144,985 | 1.723 / 89,015 | 130.4 to 131.0 |
| 5,000 | 1.475 / 6,552 | 6.497 / 632,335 | 1.849 / 448,031 | 134.9 to 137.7 |

Run backend/tests/test_reports.py with RUN_NEON_TESTS=1 for isolated integrations. BENCH_REPORTS=1 enables the Windows memory benchmark. The ordinary suite skips load benchmarks.

### Refinement run

| Rows | Preview s / bytes | PDF s / bytes | CSV s / bytes | Working set MiB |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 0.849 / 6,297 | 0.898 / 35,399 | 0.797 / 8,413 | 129.9 to 130.1 |
| 1,000 | 1.021 / 6,299 | 1.421 / 145,319 | 1.407 / 84,015 | 130.8 to 131.7 |
| 5,000 | 1.416 / 6,302 | 4.196 / 633,986 | 1.699 / 423,031 | 135.5 to 137.7 |

No slower sample observed. Fixture account labels changed length. The measurements cover statement exports, before the final category-chart spacing and font extension. They do not establish a speedup. Dashboard load measurements were not repeated.

## Verification

The December Demo Bank / Groceries fixture returned a single expense of INR 5,000.00 in parsed CSV, PDF and preview. The two-page summary, single-row statement, long-description pages and a 5,000-posting PDF were rendered locally for inspection. Playwright checked both downloads, preview invalidation, responsive themes, keyboard access and existing workflows with emulated Firebase identities. Read-only Neon checks verified TLS verify-full and Alembic 0008_budgets without schema changes.

Local full Pytest run with isolated Neon integrations passed 234 tests with zero failures and two opt-in load tests skipped. The reporting benchmark ran separately. After final PDF spacing, font and boundary refinements the focused suite passed 22 tests with one opt-in benchmark skipped. These results overlap. Vitest passed 56 tests. Both Playwright scripts, TypeScript, ESLint, Ruff, pip check, npm audit, build and credential checks passed. Vite warned about the 503.20 kB main chunk. Python dependency audit reported one unresolved advisory as described above.

## Manual acceptance

1. Choose Financial summary, generate a preview, download the PDF and compare the period, amounts and opening and closing balances.
2. Choose Transaction statement, apply account and type filters, generate and export CSV. Inspect the scope, numeric amounts and row count across all pages.

The synthetic integration fixture writes review copies under `output/pdf/` when SAMPLE_REPORTS=1. The emulated browser suite captures synthetic views under `output/screenshots/` with CAPTURE_REPORTS=1. Both directories are excluded from Git.
