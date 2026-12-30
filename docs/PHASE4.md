# SpendWise reporting and CSV import

## Review the application

Use a verified test identity with synthetic records. Do not paste credentials or upload actual statements during acceptance.

1. Create a bank account with a closing balance before this month's activity. Use Dashboard quick actions to enter income and an expense. Refund part of that expense in Transactions. Verify the visible period, totals and closing balance.
2. Pay a credit card by transfer. Check cash flow, net spending and card debt separately. Open Analytics, change the period and filter by account. Select a chart point or use **View data and transactions** to check the underlying rows. Repeat with the dark theme and a narrow viewport.
3. Open Import CSV from Dashboard or Transactions. Download the synthetic example. Choose an account, check the detected debit and credit columns and preview. Check flagged rows individually. Edit a field and recheck the preview. Cancel and check that no transactions appeared. Repeat and explicitly confirm selected rows. Reload history and upload the same file again. The retry should add zero rows.
4. Open the service status page for API and database diagnostics. The dashboard uses authenticated financial data only.

## Phase 5A reporting extension

The dashboard shows [current loan and goal information](PHASE5A.md) separately from the selected historical period. Net position retains its original account and card definition. Daily, category and period spending include only the interest portion of linked loan debits. The full debit still affects cash flow.

## Analytics contract

All API paths below use the /api/v1 prefix and the verified Firebase bearer token. Owner scope comes from the token. The account dropdown and profile timezone control are unchanged.

GET /analytics accepts period (month, last, three, six, year, all or custom), optional account UUID and category UUID. Custom dates require start and end as inclusive YYYY-MM-DD local dates, in order and no later than today. The default is this month. Three and six include the current month to date. Year starts January 1. All starts at the earliest eligible opening or activity. The frontend displays DD/MM/YYYY.

The response includes summary, previous, changes, previous_start, previous_end, current start and end, partial-month flag, first and last recorded dates, record count, monthly series, spending by category, up to five recent entries, account balances and the category catalog. Amounts and ratios travel as decimal strings. The browser converts values to numbers for Plotly coordinates only. Tables and hover text preserve exact INR strings.

The previous window is the preceding block of calendar months of the same count, including for year to date. Custom ranges compare the preceding equal number of days. A partial current month can therefore be compared with a complete prior month. The dates and partial-month label make this explicit. The API suppresses comparisons for all time or missing activity in either period. Observed entries do not establish complete statement coverage.

### Calculation rules

| Measure | Definition |
| --- | --- |
| Account balance | Opening at the close of as_of plus subsequent signed movements through the selected end. Before as_of the balance is unavailable. Asset balances increase for income, refunds and incoming transfers. Debt balances use the opposite signs. Archived accounts contribute to history. |
| Asset balances | Sum of known signed bank, cash and wallet balances. |
| Card debt | Sum of positive card debt balances. A credit in the user's favour does not conceal another card's debt. |
| Net position | Assets less signed card balances, including card credits. No loan, goal or onboarding estimate is included. |
| Income | Economic income entries in the selected dates. Openings, internal transfers and refunds are excluded. |
| Net expenses | Purchases less linked refunds posted in the period. A refund inherits the original category. A repayment is a transfer. |
| Cash flow | Signed changes in liquid accounts from period activity. Internal liquid transfers cancel across accounts. A repayment decreases cash. A card purchase increases debt without moving cash. An account filter counts the selected liquid leg only. |
| Economic surplus | Income less net expenses. |
| Savings rate | 100 times economic surplus divided by positive income. Zero or absent income yields N/A. Negative rates are valid. |
| Comparison | Current less prior value. Rate differences are percentage points. Rounding is Decimal half-up to two places for ratios. |
| Category share | 100 times category net spending divided by positive total net expenses. The donut displays positive slices only. The category list also includes negative refund totals. |

Income, spending and cash flow use dated activity even if an opening already covers those rows. The opening cutoff applies independently to each account balance. Category filtering restricts flows and recent history, leaving balances intact. The account filter includes transfers involving either side. Monthly buckets clip at the requested dates. Months without matching entries have null flows and gaps in trend charts. Recorded days without spending contribute a genuine zero. The daily average divides net expenses by days with matching activity. The highest positive day uses the earliest date in a tie. Calendar intensity scales within the visible month. Select a day to review its ledger.

Month-over-month change compares the selected portion of the final calendar month to the same days in the previous month, clipped at month end. A full month compares against the full preceding month. Missing observations suppress the change. A nonpositive prior denominator suppresses the percentage. This comparison is separate from the full-period comparison.

Use Transactions → Categories to classify custom expense categories as essential or discretionary. Classifications apply to all matching history. Default categories and other unlabelled records stay unclassified. No labels are inferred. Insights describe posted amounts only. A largest-purchase comparison requires at least three prior expenses and a current purchase above their maximum. The comparison describes observed purchases only.

PostgreSQL groups the owner's active entries by month, type, account pair, category, comparison boundaries and opening cutoffs. The shared ledger engine applies signed Decimal arithmetic to the aggregates. The history index supports the five-row recent query. No per-transaction detail queries are needed. GET /ledger additionally accepts kind=spending and uncategorized=true for drill-down.

## CSV contract

GET /imports/sample downloads fixed synthetic INR data. No user-controlled cells are exported. GET /imports?page=1 lists the newest ten confirmed batches and a more flag. POST /imports uses application/json and a streamed body limit of 30 MiB including JSON escaping and corrections. The UTF-8 CSV itself is limited to 10 MiB, 1–5,000 nonempty data rows and 2–64 unique named columns. Use comma, semicolon or tab separators. Convert other encodings or spreadsheets to UTF-8 CSV first.

1. Send account (UUID) and text (CSV string) for headers, suggested mapping and row count. The browser reads the selected file in memory. No filesystem path is sent.
2. Resend with mapping (field to zero-based column index), convention and order. Use signed for negative expenses, reverse for positive expenses, or split for separate positive debit and credit columns. Supply date and description plus amount or both debit and credit. Optional fields are reference, category, balance and currency. A recognized currency column must be mapped. Balances are checked but never posted. A category must match an active same-direction name or be empty or Uncategorized.
3. Dates accept YYYY-MM-DD, day with three-letter month and four-digit year, or numeric dates with slash, dot or hyphen. Choose dmy or mdy for ambiguous numeric dates. Auto flags ambiguity. INR, Rs., ₹, Indian or western grouping and parentheses for negatives are accepted. No rounding of input fractions beyond two places. Description length is 1–300 and reference length up to 100. The strict CSV reader and Decimal retain strings without dataframe inference.
4. Preview returns rows with a logical number starting at 2, editable fields, normalized entry, flags or an error and code, plus a review digest. To correct cells, resend edits keyed by row number and mapped field. Recheck before confirming. Unrecognized incoming credits require individual income confirmation. Suspected transfers, opening-covered rows and duplicate candidates start unchecked. Explicit refund and transfer descriptions require separate ledger review. Use linked refunds and paired transfers manually.
5. Resend the same request with the latest preview digest, confirm set to true and selected containing distinct valid row numbers. A changed preview gives 409. Invalid selections give 422. An oversized upload gives 413. Confirmation imports only selected rows and returns the batch ID, accepted and total. The receipt includes invalid and possible duplicate counts and reasons for each skipped row. These counts can overlap with skipped rows. Select Retry skipped rows or re-upload the original file to the same account and choose retry. Set retry=true throughout detection, preview and confirmation. Only unaccepted row numbers can be selected. Correct skipped rows in the preview. Previous edits are not stored. Earlier batches without accepted row metadata remain replay-protected and cannot use partial retry.

Drop or browse for the file. Recognized headers are preselected. Check the direction of signed amounts and choose an order for ambiguous dates. Type in a category field to search. Clear the field for Uncategorized or use Apply to all for repeated labels of the same direction. Creating a category saves that category immediately even if you cancel the import. Recheck edits and continue to the confirmation screen before writing any transactions.

The duplicate fingerprint uses the selected account, date, direction, amount and whitespace-normalized case-insensitive description. Source references are checked separately. A user may explicitly retain legitimate repeated entries. A unique owner, account and file SHA-256 digest prevents concurrent retries of the same file. The digest normalizes UTF-8 BOM and CRLF. An identical retry returns duplicate=true and accepted=0. A changed file triggers a fresh row review.

No raw statement, mapping or preview is stored. The server revalidates at confirmation under the same owner lock used by manual writes. Batch metadata and all entries are committed together, with rollback on error. Migration 0003_imports adds sw_imports, the owner/time index and a nullable owner-scoped import_id reference on sw_transactions. Existing rows have no import ID. Migration 0004_review adds nullable accepted_rows and classification fields with constraints. The configured Neon DNS resolver remains optional. Never enable request body logging.

## Verification

Use the commands in README and the Auth emulator procedure in IDENTITY.md. In backend, enable RUN_NEON_TESTS=1 and RUN_BENCHMARK=1 only against an approved development database. Run python -m pytest -p no:cacheprovider -q -s. The load test creates ten synthetic users with 5,000 transactions each in a disposable schema. The browser API also uses its own disposable schema. CAPTURE_PHASE4=1 writes synthetic screenshots under the ignored .cache directory when running the browser suite.

### Results on 30 December 2026

- The local main branch and GitHub main both matched Phase 3 checkpoint 48c821c before work began. The 44 original roadmap IDs remain present.
- Neon returned SELECT 1 over TLS on the pooled endpoint. Alembic advanced through 0003_imports to 0004_review without schema drift. In-memory comparisons found all prior user, profile, account, category and transaction values unchanged, excluding newly added columns.
- Pytest passed 54 cases with both opt-in flags. Coverage includes owner isolation, invalid input, amount and date precision, the file-size and row limits, split and signed columns, source references, mixed currencies, concurrent retries, forced rollback after insert, opening cutoffs, full and partial refunds, card repayments, negative surplus, undefined rates and exact prior-period changes.
- Vitest passed 23 cases including amount formatting, chart tables, filters, calendar gaps, single-month summaries, missing values and CSV selection defaults. ESLint, TypeScript, the Vite production build, Ruff and pip check passed. npm audit and pip-audit reported no known vulnerabilities in the audited dependencies.
- Both Chrome Playwright suites passed. Checks covered the service page and offline recovery, sign-in and profile regressions, ledger editing, sample download, corrected and duplicate CSV rows, split-column detection, category creation, bulk assignment, partial acceptance and skipped-row retry, six months of synthetic history, exact comparison messages, chart tables, category filtering and linked transaction history. Browser authentication used the demo Firebase emulator with a dedicated Neon schema. No live Google or email account was used by automation.
- Synthetic dashboard captures show [desktop](verification/phase4/dashboard-desktop.png), [mobile](verification/phase4/dashboard-mobile.png) and [dark mode](verification/phase4/dashboard-alt.png). Analytics captures show [desktop](verification/phase4/analytics-desktop.png), [tablet](verification/phase4/analytics-tablet.png) and [mobile](verification/phase4/analytics-mobile.png). CSV captures show [upload](verification/phase4/import-upload.png), [review](verification/phase4/import-review.png), [mobile](verification/phase4/import-mobile.png) and [confirmation](verification/phase4/import-confirm.png). The values belong only to disposable test users.

### NFR-01 benchmark

Windows, Python 3.13, HTTPX ASGI transport, real network to pooled Neon over TLS, substituted verified identities. One user per concurrent request. Each synthetic account contained 5,000 expenses across twelve months. API timings include server validation, PostgreSQL round trips and client JSON decoding. They exclude browser rendering, public HTTP transit, live Firebase verification and user review time. The Neon tier and an idle-compute cold start were not independently measured. The database was already awake. CPU figures are process time for the test client and API together.

| Measurement | Result |
| --- | --- |
| 5,000-row CSV, header detection through confirmed commit | 4.813 seconds elapsed, 1.422 CPU seconds |
| Initial ten concurrent all-time dashboard requests | 2.021 seconds maximum |
| Five subsequent waves of ten concurrent requests | p95 1.245 seconds, maximum 1.246 seconds, 0 errors in 50 requests |
| Dashboard CPU including the initial wave | 1.891 seconds |

The p95 is the 48th ordered value of 50. Both measured targets passed. The dataset exercises volume and concurrency with one account per user. Timing with many different accounts, categories and years can vary.
