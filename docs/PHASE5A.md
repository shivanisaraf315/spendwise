# Phase 5A financial planning

Phase 4 checkpoint `10c5967` is the baseline. The protected React pages are [/savings](http://localhost:5173/savings) and [/loans](http://localhost:5173/loans). Use synthetic data for review. The planning services perform no automatic postings. No simulation, financial advice, AI service or scheduled payment job is included.

## Storage and ownership

Run Alembic from backend with the normal Neon configuration. Apply `python -m alembic upgrade head` before serving the updated API. Verify with `python -m alembic current` and `python -m alembic check`. Migration `0005_planning` follows `0004_review`. It creates five tables with no data backfill or changes to existing tables. Downgrade refuses to discard history.

| Table | Meaning |
| --- | --- |
| sw_goals | Target, deadline, priority, planned monthly contribution, revision and archive state |
| sw_allocations | Immutable signed goal changes with owner-local display dates |
| sw_reserves | One revisioned designation and estimate settings per user |
| sw_loans | Original terms, outstanding balance and remaining term at tracking start |
| sw_payments | Ordered principal and interest splits with one unique ledger debit per payment |

PostgreSQL stores money in NUMERIC(16,2) and annual percentage rates in NUMERIC(8,4). Composite foreign keys include the Firebase UID. The existing ledger repository locks the verified owner for each transaction. Concurrent writes recheck available money and revisions while holding this lock. A stale request, repeated identity or reused debit fails without a second write. Ledger insertion, payment split and loan revision commit together. No client UID or onboarding balance is accepted as ledger funding.

## API

Use the verified Firebase bearer token under `/api/v1/planning`. Send INR values as decimal strings with at most two fractional digits, annual percentages with at most four, ISO dates and UUIDs. The response uses decimal strings. Dates display as DD/MM/YYYY in the profile timezone. Each PUT or DELETE takes `?revision=` with zero for a new resource or the latest resource revision for updates. Child events use the parent revision and a fresh client UUID. Reuse the same UUID after uncertainty and refresh on conflict. Successful mutations return HTTP 200 and the client reloads the snapshot.

| Method and relative path | Request or result |
| --- | --- |
| GET / | Use the prefix without a trailing slash. Returns current liquid, available, allocated, monthly surplus, accounts, eligible debit choices, goals, loans, schedules, histories, reserve and estimate sources. |
| GET /summary | Current goal count, earmarked funds, loan principal and earliest due date. Independent of the dashboard history filter. |
| PUT /goals/{id} | name, target, deadline, priority (high, medium, low), monthly |
| PUT /goals/{id}/allocations/{event} | action (contribute or withdraw), positive amount |
| PUT /reserve | designated, months (1–120), monthly, optional target and optional essential and debt overrides. Blank overrides use automatic values. |
| PUT /loans/{id} | name, principal, opening, tenure, remaining, start and either rate (including zero) or payment for an unknown rate |
| POST /calculator | Same terms with known rate. Computes a projection without writing. |
| PUT /loans/{id}/payments/{event} | account, amount, date, prepay, optional existing expense entry UUID, actual interest for an unknown-rate instalment |
| DELETE /goals/{id} or /loans/{id} | Archive without deleting history. A partly repaid tracked loan must be paid off before archiving. |

Errors use 401/403 for authentication and verification, 404 for missing owned references, 409 for conflicts including over-allocation, 422 for invalid terms and 503 for unavailable storage. Keep payloads, bearer tokens and personal data out of logs.

## Financial conventions

### Savings and goals

- The shared ledger engine applies the opening cutoff separately to each account. Eligible liquid savings sum signed balances of active bank, cash and wallet accounts. Archived accounts and credit cards are excluded from this pool. Monthly economic surplus is reported separately. Onboarding savings and income never fund goals.
- Available = eligible liquid − active goal allocations − designated reserve. A negative result is displayed as a shortfall. A contribution must fit both available funds and the target gap. Withdrawals cannot exceed the goal balance. Neither changes a ledger balance. Archiving releases earmarks, retaining the historical allocations and status in the archive.
- Progress = 100 × allocated / target. Completion allocates the exact gap. Withdrawing reopens a completed goal. Editing the target below the allocation is rejected. Multiple priorities are descriptive and never cause automatic transfers.
- Count whole monthly anniversaries from today through the deadline, clipping to the last valid day of short months. Required monthly = remaining / max(1, anniversaries), rounded upward to paise. If no anniversary remains, fund the gap now. Estimated completion advances by ceil(remaining / planned monthly) months. The rate is a user estimate, never an inferred standing order. Missing or zero pace yields no ETA. A funded goal is completed, a projected finish by the deadline is on track, otherwise the goal is behind schedule.

### Loans

Use a positive original principal, initial outstanding from zero through principal and 1–600 months. The first tracked due date is the original first repayment date shifted by original tenure less remaining months. Each date uses the original day capped at month end. No missing repayments are invented. Remaining term and opening principal are the starting snapshot, independent of the current date.

- For outstanding P, monthly rate r = annual percentage / 1200 and remaining months n, EMI = P × r / (1 − (1 + r) raised to −n). At zero rate use P/n. Decimal values round half up to paise. A positive balance needs at least one paise of principal amortization. Cap the payment at the amount owed and clear residual principal plus interest on the final instalment.
- Projected monthly interest = opening balance × r, rounded half up. Principal = payment − interest. Subtract principal from outstanding. Totals combine actual and projected interest from tracking start, plus initial outstanding for total repayment. Progress compares current outstanding with original principal. An unknown rate requires a contractual EMI and manual interest split. It has no projected interest total or amortization schedule.
- Payments are chronological, interest first, up to the open instalment. Partial payments leave the remaining split due without charging interest twice. Before the next due date a principal-only prepayment reduces future interest and may shorten the term. No daily interest, floating rates, penalties or lender-specific fees are modelled. Enter additional overdue instalments separately. Terms lock after the first payment. The loan name remains editable.
- Link a matching unrefunded liquid-account debit or explicitly create one. A matching unlinked debit on that account, day and amount must be reviewed before creating another. A linked debit is immutable. The full amount reduces cash and only interest is economic spending. Principal reduces loan liability. The Phase 4 account-based net position still excludes loans, which appear separately. Payment corrections and reversals are outside this workflow.

### Emergency reserve

The designation is a separate earmark. Funding is the lesser of the designation and nonnegative liquid savings after active goals. Monthly obligations combine essentials and required debt. For essentials, use the preceding calendar month's explicitly essential expenses less linked refunds, floored at zero and excluding linked loan payments. Fall back to the profile estimate when there are no classified observations. Partial classifications can understate spending. For debt, use each active loan EMI once, using the remaining payment in the final instalment. With no loan records use the profile estimate. Explicit overrides replace the whole relevant input, including explicit zero. Review other debts when adding tracked loans.

The [Decision Lab](PHASE5B.md) also reports accessible liquidity outside goals, after card debt. Its recurring expense sources and scenario overrides can differ from this page. Compare the designated figure and the underlying obligations when reconciling the two.

Coverage = funded / obligations, rounded half up to two decimals. Unknown or zero obligations yield unavailable coverage. A fixed target overrides months × obligations. Gap = max(0, target − funded). Time to target is the ceiling of gap / planned monthly reserve contribution. Zero gap yields zero months and a missing positive pace gives no estimate. Projections assume the entered amounts remain available and create no transactions.

## Verification

### Local verification on 30 December 2026

- Neon pooled TLS and SELECT 1 succeeded. The migration advanced from 0004_review to 0005_planning. Alembic detected no additional operations. In-memory before and after comparisons of all pre-existing public rows matched.
- 67 Pytest cases passed with RUN_NEON_TESTS=1 and RUN_BENCHMARK=1. The tests include zero and high rates, reference EMI ₹8,884.88 for ₹1,00,000 at 12% over twelve months, month-end clipping, partial and early payments, zero outflows, missing estimates, concurrent goal funding, release on archive, replay protection, cross-owner attempts and reconciliation of a linked ₹200 payment with ₹120 interest.
- Synthetic 5,000-row import took 9.192 seconds. Across 50 warm analytics requests at ten concurrent users, p95 was 1.539 seconds with zero errors. These are the Phase 4 regression benchmarks and do not measure browser rendering, planning latency or a cold database.
- 27 Vitest cases passed. ESLint, TypeScript, Ruff, Vite production build and pip check passed. npm audit and pip-audit reported no known vulnerabilities in the audited dependencies.
- Use the [identity QA procedure](IDENTITY.md) for Playwright and set CAPTURE_PHASE5=1 for local synthetic screenshots. Browser authentication uses the demo emulator and a separate Neon schema. Tests do not use personal Google accounts.

Both Chrome Playwright suites passed. They verified goal and loan creation and editing, allocation, withdrawal, completion, archive, reserve, EMI, payment and prepayment, dashboard links, reload persistence and the earlier identity, ledger, CSV, analytics and offline flows. Public records and the list of schemas matched before and after each run. The credential scan flagged no tracked or proposed files.

| Synthetic captures | Desktop | Tablet | Mobile | Dark |
| --- | --- | --- | --- | --- |
| Savings and emergency fund | [1440](verification/phase5a/savings-1440.png) | [768](verification/phase5a/savings-768.png) | [375](verification/phase5a/savings-375.png) | [Dark](verification/phase5a/savings-alt.png) |
| Loans and amortization | [1440](verification/phase5a/loans-1440.png) | [768](verification/phase5a/loans-768.png) | [375](verification/phase5a/loans-375.png) | [Dark](verification/phase5a/loans-alt.png) |

### Manual review

1. With synthetic data, confirm the dashboard links to both planning pages. Compare the spending summary before and after earmarking funds. Enter a goal, contribute, withdraw and edit the target. Try a second goal that exceeds the available pool. Archive a funded goal and verify the released funds and retained history.
2. Set reserve funding to ₹6,000 against ₹1,500 essentials and ₹500 required debt for four months. Expect three months covered and a ₹2,000 gap. Set both outflows to zero and check unavailable coverage. Clear the overrides to return to automatic sources.
3. Try the calculator without saving. Add a known-rate loan, record one partial payment and compare the remaining instalment with the schedule. Link an existing debit for the balance. Verify gross cash flow and interest-only expenses in Transactions and Analytics. Make a principal prepayment before the next due date and review the shortened schedule. Reload to confirm persistence.
4. Review both themes and keyboard navigation on desktop, tablet and mobile. The progress values have accessible labels. The chart breakdowns, payment histories and amortization table provide text alternatives.

### Limits

The current snapshot loads the owner's ledger, eligible debit choices and projections in memory. Larger histories may need pagination. One owner-wide pool supports goals and the emergency reserve. There are no account-specific earmarks. Onboarding and user estimates do not guarantee available cash or forecast completion. Browser testing does not constitute a full screen reader or WCAG audit.
