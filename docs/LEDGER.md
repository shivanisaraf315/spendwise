# Phase 3 Financial Core

Phase 4 adds [reporting and CSV provenance](PHASE4.md) over these contracts. Manual posting and date limits now use the owner's profile timezone. The history endpoint also supports `kind=spending` for expenses with their refunds and `uncategorized=true` for uncategorized spending.

## Phase 5A extension

[Loan payments](PHASE5A.md) reference a single expense debit, either existing or created atomically. The transaction amount is gross cash outflow. Subtract the linked principal when computing economic expenses. The payment split is immutable and linked debits cannot be refunded, deleted or edited independently. Goal and emergency earmarks never post transactions.

## Phase 6 extension

[Budgets](PHASE6.md) use net economic expenses across all accounts on the posting date. Linking a bill attaches one existing non-EMI expense. Recording a new payment creates a single expense in the same database transaction as the occurrence. Deleting that expense reopens the scheduled date if still in the rule. Change amounts through the ledger. Linked account and category changes are rejected to keep the payment association valid.

## Manual acceptance

Use a verified test identity and synthetic records only. Check which database the server uses before entering anything. A local database has independent profiles, even with the same Firebase login. Local records do not sync to Neon.

1. Complete onboarding. Open Accounts, create a bank account with ₹1,000 at yesterday's close, a wallet with zero and a credit card with zero debt. Confirm that onboarding estimates have no effect.
2. In Transactions, create an expense category. Enter today's ₹500 bank income and ₹200 card purchase. Refund ₹50 from that expense. A further ₹151 refund must fail.
3. Transfer ₹150 from bank to card. Expect ₹1,350 bank, zero card debt, ₹150 net expenses, ₹350 economic surplus and ₹350 net cash flow. A bank-to-wallet transfer should leave both summary measures unchanged.
4. Edit and delete the wallet transfer. Archive its wallet and the custom category. Confirm historical references remain visible. Filter by date, search, sort and clear. Refresh and sign back in. Check a different test identity has independent data. Repeat in dark mode on a narrow screen.

## Storage and API

Migration `0002_ledger` adds sw_accounts (F06), sw_categories (F07–F09) and sw_transactions (F07–F09). Each has a composite UID and UUID key, revision, archive marker and creation/update timestamps. Composite foreign keys bind account, destination, category and original expense to the same owner. Indexes cover references and dated history. Category names are unique per owner and kind ignoring case. Downgrade deliberately refuses to discard records.

All routes use the `/api/v1` prefix and the existing verified Firebase bearer token. A synced verified sw_users row is required. Operations lock that owner row within one database transaction. Keep access logs disabled and exclude search strings from proxy logs.

| Method and path | Contract |
| --- | --- |
| GET /ledger | Returns accounts with balances, categories, transactions, count and summary. Initializes default categories on first use. Supports q, account, category, kind, start, end, sort (newest, oldest, highest, lowest) and page (one-based, ten entries, UUID tie-break). The count and summary use all matching transactions before sorting and pagination. Date limits are inclusive. Account balances still include all activity through the end date. |
| PUT /accounts/{uuid} | name, kind (bank, cash, wallet, credit), opening, as_of, optional currency INR |
| PUT /categories/{uuid} | name and kind (income or expense). Built-ins are read-only. |
| PUT /transactions/{uuid} | kind, amount, account, date, optional description, external_id and category. A transfer requires a different destination and no category. A refund requires original and the same account and category as its expense. |
| DELETE /{resource}/{uuid} | Use accounts, categories or transactions. Archives the record. Deleted entries leave active calculations. |

Supply `?revision=0` with a fresh client UUID for creation. Repeat the same request with that UUID after an uncertain outcome. A different UUID represents a separate operation. PUT edits replace fields and preserve kind. PUT edits and DELETE require the current positive revision. Successful writes return the revision. Reload /ledger for totals. Authentication failures return 401 or 403, missing owned references 404, conflicts 409, invalid inputs 422 and database unavailability 503.

## Transaction filters

Apply sets the account, category, transaction type, dates, search and sorting in the Transactions URL. The URL also records the selected page. Refreshing, browser navigation and chart links use the same filter state. Clear returns to all accounts, categories and dates on page one. Search text may be visible in browser history. Avoid including private search terms when sharing links.

The heading describes the applied selection. The five cards cover all matching rows even when only ten appear on screen. An empty match returns five zero amounts. The Expenses and refunds option includes both kinds. Filtering to refunds alone can produce negative net expenses. Refund eligibility always uses the complete linked history.

A selected account includes incoming and outgoing transfers. Only the selected liquid leg contributes to cash flow. Across all accounts, internal liquid transfers cancel. Card settlements and loan principal change liquid cash without creating expenses. A matching loan debit contributes only its interest to net expenses. Savings earmarks create no transaction rows.

## Financial conventions

Use decimal strings up to 14 integer digits and two fractional digits, stored as NUMERIC(16,2). Amounts must be positive. Opening balances can be signed. Dates use YYYY-MM-DD on the wire, DD/MM/YYYY in history and native browser date pickers. Posting dates use India time and exclude the future.

Opening is the closing balance on as_of. Earlier and same-day entries remain in history and period reporting. Only later movements affect the current account balance. Positive credit balance means debt owed. A negative credit balance is a credit in the user's favour. Negative asset balances remain visible.

A transfer is one record with two opposite movements. Credit purchases increase debt and expenses. Credit repayments reduce liquid cash and debt. Income minus expenses net of linked refunds is economic surplus. Net cash flow counts signed movements in non-credit accounts. Internal liquid transfers cancel. Refunds use their own posting dates, cannot predate the purchase and cannot exceed its unrefunded amount. Remove linked refunds before deleting a purchase. No balances are copied from onboarding or stored as mutable totals.

## Verification on 30 December 2026

- GitHub HEAD and local checkpoint matched 5675e86 before work. Baseline passed 14 Pytest cases with one database skip and seven Vitest cases.
- Local PostgreSQL 16 upgraded through both revisions. Alembic current reported 0002_ledger and check found no drift. A rolled-back write to the migrated schema preserved the maximum opening value exactly.
- 31 Pytest cases passed with the development database flag, including the Phase 2 integration test, authorization, isolation, retry, concurrent edit and refund conflicts, date cutoff, invalid inputs, pagination, transfer deletion and balance restoration. Each integration case uses a disposable schema. Use the commands in [Identity](IDENTITY.md) with a development database only.
- 16 Vitest cases passed. Ruff, pip check, ESLint, TypeScript and production build passed. npm audit and pip-audit of pinned application requirements reported no known vulnerabilities. Environment files and temporary tools are Git-ignored.
- Both Chrome Playwright scripts passed using the [existing browser setup](IDENTITY.md). Coverage includes the shell, offline recovery, identity flows, emulated Google linking, account edits and archive, custom category, transfer, income edits and deletion, expense, refund, reload and sign-in restoration. Transaction layouts were checked at 375, 768 and 1440 pixels.
- Windows default DNS refused both pooled and direct endpoint queries. Two independent resolvers returned public addresses. The optional application resolver restored the original pooled connection using full certificate verification and required channel binding. A TLS 1.3 probe and a real SELECT 1 succeeded. The API remained connected to Neon after shutdown of temporary PostgreSQL.
- Applied 0002_ledger over 0001_identity on Neon. Both user rows and both profile rows matched before and after migration. Alembic found no drift. The three new public tables were empty immediately after migration.
- On Neon, 33 Pytest cases and both Playwright suites passed. Browser registration, reload and sign-in used the Firebase Auth emulator with a separate Neon schema. The normal server used its existing Firebase configuration. No live Firebase login was automated. After both suites finished, no disposable test schemas remained. Manual acceptance and release checks remain separate.
- After manual review, the browser suite verified the active sidebar link, account edit values, preselected account on transaction creation and action-specific notifications. It checked both ledger pages at 375, 768 and 1440 pixels in both themes. All regression suites passed again.
- The initial implementation reads the owner's ledger into memory for calculation and pagination. Benchmark larger histories before scaling. The manual workflow accepts linked refunds only. Imports, unmatched item review, goals and loan schedules remain outside Phase 3.
