# Phase 6 · Budgets, bills and alerts

Open [Budgets](http://localhost:5173/budgets) after onboarding. Use the month picker or previous and next buttons. Create or edit a monthly limit and optional category limits. Copy fills the editor from the nearest earlier saved month. Review before saving. Archiving removes a plan from active history while preserving its database rows and ledger. The history tab includes future plans. Categories link to the matching spending and refunds in Transactions.

The dashboard shows the open month and the next active bill. Analytics shows a matching comparison for the current month across all accounts or one allocated category. Account-specific and multi-month filters hide the comparison because limits cover all accounts for one month. The bell opens current notifications and preferences throughout the signed-in workspace.

## Calculation contract

- Use the profile timezone, calendar months, INR and Decimal arithmetic. Round currency and displayed percentages half up to two decimals. Compare thresholds before rounding.
- Sum all posted expense debits less linked loan principal and posted refunds. Count cash and card purchases, including imports. Exclude income, transfers, card repayments and savings or emergency earmarks. A refund reduces the original category in the month posted. Refunds from prior purchases can produce negative net spending and remaining funds above the limit.
- Utilization equals 100 × spending / limit. Only the progress bar clips to 0–100. Remaining equals limit less spending. Overspent equals the positive part of spending less limit. Missing limits have no utilization or remaining value. Zero income has no effect.
- Category limits subdivide the monthly total. Unallocated equals total less limits. Warn when negative. Unbudgeted spending covers every category without a limit, including uncategorized activity. Attention counts allocated categories at or above the first threshold.
- Daily allowance divides positive remaining funds by calendar days left including today. Future months use their full length, closed months have no allowance. The chart compares cumulative actuals with the monthly limit spread evenly across calendar days.
- Net pace divides actual net by elapsed days. The previous comparison covers the corresponding month through the same day, clipped at month end, or the whole preceding month for a closed period. Missing comparison activity stays unavailable. Only categories observed in both periods contribute to reported increases.
- Month-end estimate adds actual net, scheduled unpaid bills due in the month and average daily unlinked positive expenses times days after today. Linked payments count once in actuals. Skipped, paid, paused and archived obligations contribute no planned amount. Projected remaining and excess use the same limit formulas. Require an open month, seven elapsed days, three distinct non-bill spending days and no single expense above half the sample. These are transparent coverage guards. They cannot detect all exceptional purchases or incomplete records. Link purchases already entered manually or imported. Unlinked bills can otherwise appear in both actual and planned activity.

## Visual indicators

Green indicates spending within budget. Amber covers approaching, near and reached limits. Red indicates overspending. Progress bars use the same colours as the visible status text. The notification centre and budget overview pair a calendar, warning triangle or urgent circle with a text label. Upcoming payments are reminders, overdue payments and overspending are urgent, and remaining risks are warnings. Long bill controls wrap on narrow screens. The notification panel scrolls within the viewport.

## Alert lifecycle

A verified owner's budget read reconciles active risks using the current month, even while viewing another month. The browser requests this on session access, financial writes, budget changes and bell opening. No scheduled delivery, push or external messaging runs. Changes between observations can be missed. Other tabs refresh on access or refocus.

Default actual bands start at 80% and 90%, then exactly 100% and above 100%. Configure two ordered integer thresholds below 100. Show the highest applicable band per scope. A projected excess has a separate label and disappears on actual overspending. Bills use their configured reminder lead. EMIs use seven days. Overdue dates replace upcoming warnings. Planning uses existing behind-schedule goals and positive configured reserve gaps.

Each owner and event key has one row. Budget keys include month, scope and severity. Payment keys include the obligation, due date and state. An unchanged band keeps read and dismissal flags even if its message changes. Leaving a band resolves its row. Entering another band, including a lower band after a refund, activates the corresponding row. Re-entry resets its timestamp and flags. Disabling a group resolves its active rows on evaluation. Re-enabling can reactivate current risks. Dismissal hides a warning and reading clears its unread count. Neither changes financial state. The centre lists active, undismissed rows, newest first. Resolved history is retained internally.

## Recurrence and storage

Apply additive Alembic revision `0008_budgets` after `0007_stress`. Composite owner references protect accounts, categories, transactions, budgets and bills. Existing ledger user locks serialize checks and writes. Revision mismatches and duplicate links return conflicts.

| Table | Invariant |
| --- | --- |
| sw_budgets | One active positive limit per owner and month |
| sw_budget_limits | One positive allocation per budget and expense category |
| sw_bills | Owner account, category, amount, cadence, dates, reminder and pause state |
| sw_bill_events | One row per bill and handled date. A unique linked expense denotes paid, null denotes skipped |
| sw_alert_settings | One preference set per owner |
| sw_alerts | Unique owner and event key with separate resolution, read and dismissal state. Ignored suggestions use a reserved key prefix |

Weekly dates advance in seven-day steps. Monthly, quarterly and yearly dates shift independently from the anchor by one, three or twelve months per occurrence. Clip to the last valid day and return to the anchor day when possible. The end date is inclusive. A paused bill retains pending dates. Rule edits preserve handled dates and transaction references. Changing the anchor may replace unhandled dates. The earliest outstanding date is actionable first. A due date never posts an expense.

Three consecutive matching account, category and description observations at an exact supported cadence can suggest a bill using the latest amount. Dismissal suppresses that observation. Confirmation saves only a plan. No inferred loan schedule is created. Linking requires an owned, unarchived non-EMI expense from the bill account and category on or after the start. Users choose the applicable transaction because payment dates and amounts can vary. Recording requires confirmation and posts the expected amount today atomically. Deleting a linked expense removes its occurrence link. Ledger principal splits remain protected.

## REST API

Authenticated routes are relative to `/api/v1/budgets`. Send UUID keys, ISO dates and positive money strings with up to 14 whole and two fractional digits. The UI displays Indian grouping and DD/MM/YYYY dates.

| Method and path | Contract |
| --- | --- |
| GET root | Optional month YYYY-MM-01 and compact flag. Returns report, bills, preferences and current alerts. Full mode adds history, suggestions, accounts, categories and eligible expenses |
| PUT /months/{id}?revision=N | Month, amount and limits array of category UUID and amount. No duplicate category or month. Revision zero creates |
| PUT /bills/{id}?revision=N | Name, account, category, amount, frequency, start, anchor, optional until, reminder 0–90 days, notes, paused |
| DELETE /months/{id} or /bills/{id} | Supply current revision as query parameter to archive |
| POST /bills/{id}?revision=N | Due and action skip, link with entry UUID, or record with confirmed true |
| PUT /preferences | Early and near thresholds plus budget, payments and planning flags |
| POST /notifications/{action} | Read, dismiss or ignore with key query parameter, or all to mark all read. Use lowercase actions |

## Manual acceptance

Use a separate synthetic identity.

1. Create a monthly plan with two category limits. Check category spending against its transaction drill-down and copy the plan into next month.
2. Plan a bill, link a matching existing expense and verify actual spending is unchanged. Skip the next occurrence.
3. Cross a category threshold, mark the alert read, refresh and refund enough to move below the threshold. Confirm the warning resolves.

## Verification on 31 December 2026

The independent synthetic scenario used a ₹30,000 budget with rent, groceries, shopping and other limits of ₹15,000, ₹6,000, ₹4,000 and ₹5,000. Actuals of ₹15,000, ₹5,000, ₹4,500 and ₹1,500 yielded ₹26,000 net, ₹4,000 remaining and 86.67% utilization. Rent reached 100%, groceries 83.33% and shopping 112.50%. A ₹1,000 linked refund reduced shopping to ₹3,500 (87.50%) and cleared its ₹500 excess. Overall net became ₹25,000 with ₹5,000 remaining.

- Default Pytest passed 108 with nine opt-in skips. The Neon-enabled run passed 113 with the load test skipped before three more unit cases were added. All 10 final Phase 6 tests passed with Neon enabled, including preference validation, ownership, prior and future months, archiving, duplicate prevention and payment history. The separate benchmark passed. Counts overlap. The first Neon run emitted a local Pytest cache permission warning. Subsequent runs disabled the cache.
- Vitest passed 44 tests including severity labels. Both Playwright suites exercised synthetic workflows, including Auth emulator registration and linking, CSV, dashboard, analytics, transaction filters, planning, decision lab, budget creation, payment confirmation, keyboard notification access, responsive layouts, themes and copying. Mobile checks compare bill and notification content widths with their containers. The offline test deliberately disconnects the browser.
- TypeScript, ESLint, Ruff, production build, pip check, npm audit, pinned pip-audit, credential pattern scan and Git whitespace checks passed. Vite reports a 501 kB main bundle before compression. The notification module loads separately.
- The full migration chain ran first in a disposable transaction. Neon client TLS used verify-full. All pre-existing application rows compared equal before and after the additive upgrade. Alembic check reported no drift. Integration tests used disposable schemas and synthetic users. Only the example environment files are tracked.
- Ten concurrent users with 5,000 transactions each had warm analytics API p95 of 1.447 s over 50 requests, maximum 1.539 s and zero errors. First-wave maximum was 1.369 s. The 5,000-row CSV workflow took 6.013 s. These meet the 3 s and 60 s targets. Fourteen small synthetic budget reads including a simultaneous pair took 1.080–2.205 s after optimization. These are separate API measurements. Browser paint, sleeping compute and a 5,000-row budget workload were not benchmarked. Budget evaluation scans the owner's ledger and large histories may take longer.

## Synthetic review captures

[Desktop](verification/phase6/desktop.png) · [Tablet](verification/phase6/tablet.png) · [Mobile](verification/phase6/mobile.png) · [Dark](verification/phase6/dark.png)
