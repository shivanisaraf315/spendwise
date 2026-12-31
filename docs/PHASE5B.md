# Phase 5B · Financial Decision Lab

Phase 5A checkpoint `aaccde018569728bd487e61b3cc3554a034082b5`. The authenticated purchase workspace covers F25, F26, F27 and purchase-specific saved variants of F29. All 44 roadmap IDs remain. [Phase 5C](PHASE5C.md) extends the Decision Lab with stress testing. Both workflows share the baseline resolver, with separate scenario storage. Purchase rules are unchanged.

## Workflow and safety

Open [Purchase simulator](http://localhost:5173/decision-lab). Review current commitments, enter a name, category, price, priority and purchase date. Select pooled funds or a specific payment account. Choose cash, full EMI or a partial down payment with EMI. Only explicitly linking a goal makes its savings available. Review estimates and calculate. Edit any field and calculate again to compare alternatives. Results expire on edits. No automatic purchase or financing action exists.

React loads the route on demand. The purchases feature owns the editor, report and validation. Plotly is shared with Dashboard, with simulation-only figures instead of transaction links. Currency math stays in FastAPI. The purchases repository reads the authenticated owner's ledger, profile and plans. The service constructs the calendar and quotes. The decisions module explains each result. Simulations never call ledger or planning writes.

## Inputs and sources

- Active bank and wallet balances come from the existing ledger calculator. Profile savings or an explicit estimate can stand in only when no liquid account exists. Outstanding positive card debt is held back once. Card spending counts in spending history, repayments and transfers do not. Dated loan payments include principal and interest once. Principal affects cash and debt, only interest is a borrowing expense. Earmarks restrict available liquidity without becoming expenses.
- Use the median of each series across the three previous closed calendar months in India. The open month is excluded. Require an observation in each month per series. For each expense class subtract refunds, floor at zero and exclude linked loan payments. Missing classification invalidates the expense split. A median reduces the influence of a single unusual month. Variation is flagged. A transaction cannot prove the month was recorded in full.
- Incomplete series fall back to profile estimates. Explicit emergency plan estimates take precedence for essentials and debt. Tracked repayments take precedence over profile debt where loans are recorded. Enter total debt commitments including any untracked payments. Debt estimates cannot fall below tracked payments. Unknown loan rates use reported contractual payments and term. User overrides take priority for the scenario only. Blank and explicit zero differ.
- Emergency protection uses the greater of designated funds and the target. Use a fixed target if provided, otherwise months × (essentials + debt). A supplied target override changes the target explicitly. Designated funds remain protected. A fixed amount alone has zero incremental months unless the user supplies months. Additional protection during financing equals the proposed EMI × reserve months.
- All goals hold their allocated funds. Future contributions are capped at remaining gaps. A linked goal releases at most the purchase cost, as money is spent. Unused linked funds and other allocations remain protected. Contributions to the linked purchase stop at purchase. Possible delays flag existing behind-schedule goals, inadequate surplus for contributions or a projected shortfall. No new deadline is promised.

## Calculations and decisions

Use Decimal INR rounded half up to paise. Unallocated funds equal liquid funds less outstanding cards, allocations and protected emergency funds. Monthly disposable cash equals income less essentials, discretionary expenses and debt payments. Saving capacity subtracts planned goal contributions. Post-purchase surplus subtracts new EMI from disposable cash. Debt to income is 100 × monthly debt payments including proposed EMI divided by income. Nonpositive income yields no ratio. Coverage divides nonnegative liquidity outside goals by essentials plus debt including EMI. Zero costs yield no coverage ratio. Designated coverage is shown separately.

For financed principal P, annual percentage divided by 1200 gives r. Phase 5A computes payment P × r / (1 − (1 + r)^(−n)), or P / n at zero interest. Round each month's interest on remaining principal and adjust the final instalment to clear the balance. Upfront cost is cash price or down payment plus applicable fees and charges. Total purchase cost equals price plus schedule interest, financing fee and other upfront charges. Compare instalments and total cost together.

Recurring net flows settle on monthly anniversaries, clipped at month end. Replace tracked monthly debt with its actual scheduled dates. Outstanding overdue amounts fall due today. New payments start one month after purchase. Check the purchase date and all subsequent events through the later of the outlook end and final payment. At each event subtract cumulative payments, earmarks and protected reserves from projected liquidity. The lowest cushion determines any shortfall. The additional funding requirement is the larger of that shortfall and the selected account's upfront deficit. Future income is never assigned to a particular account. The cash price ceiling uses the minimum cushion adjusted for price and unused linked savings, capped by the selected account after charges.

1. **Insufficient financial information** when required inputs are unknown. Supply estimates or complete records.
2. **Better to wait** when a gap exists and a later feasible monthly date is found. Search today and monthly anniversaries through the selected horizon, checking the full payment schedule for each candidate. The selected date is also checked. The search also checks contractual releases when current capacity is nonpositive. A date requires projected funds to pass the actual checks.
3. **Currently unaffordable** when a gap remains with no later feasible date. Try a smaller price or additional unrestricted funds.
4. **Affordable with caution** when protected funds hold but estimates, variable history, loan uncertainty, nonpositive surplus, goal risks, missing debt ratio or a selected threshold warrants review.
5. **Affordable** when all checks pass without caution flags. Equality at the reserve boundary passes with caution. An optional purchase adds a prompt to compare waiting. Priority never waives protection.

The adjustable forecast starts at 24 months (range 1–120). The caution cushion starts at zero. A minimum cushion at or below it triggers caution. The optional debt percentage triggers at or above the chosen value. These are simulation controls, not universal lending rules. No interest on savings, inflation, income growth, variable-rate resets or intramonth payroll timing are inferred. A fixed horizon can miss later risks. Sampled charts complement full event checks. Projections are estimates and do not constitute financial advice.

## Refinement after manual review

### Liquidity and sustainability

The original dated path already deducted tracked loans on their payment dates, but displayed surplus, goal pressure, coverage and debt ratios still used today's commitments at future dates. A single feasible date could obscure a recurring deficit. The refined engine retains the five verdicts and reports these checks separately.

- The upfront check tests the immediate debit, payment account, protected goals and emergency requirement. Liquidity feasibility also checks every remaining dated event. The earliest date is the first passing candidate, including today, monthly anniversaries and the selected date. A suggested later date uses the same projection as recalculation. Future income is pooled. No automatic transfer to the chosen account is assumed.
- The monthly debt baseline consists of tracked repayments plus the positive excess of a total estimate over tracked payments. Tracked contracts replace the profile debt estimate when contracts exist. Emergency settings and explicit estimates cannot reduce tracked debt. The excess continues indefinitely. After each contract's final debit, its recurring payment drops out of future surplus, debt ratio and months-based reserve calculations. Actual debits still follow dated amortization, partial payments and prepayments. Principal balances decline through these payments. They are never deducted again as a lump sum.
- For sustainability, also require nonnegative monthly surplus after other planned contributions at purchase and across instalments, including any adjusted final payment. Future fixed payments expire and goal contributions decline or end at their targets. The forecast keeps income and living costs constant. Passing this check can still carry caution for uncertain assumptions. A negative recurring surplus always raises risk.
- A temporary deficit resolves with scheduled payoff under the assumptions. A persistent deficit remains even after all tracked and proposed loans end. The pre-goal draw sums negative monthly cash flows in absolute terms, without offsetting them by positive months. The contribution-inclusive draw adds goal commitments before taking each shortfall. These gross draws describe funding needs. Linked money can cover some repayments. The dated protected minimum determines feasibility. Runway is the whole number of initial monthly deficits covered by positive unprotected funds at purchase, before future goal contributions and payment changes. It is a constant-rate comparison only.
- The expandable table shows the no-purchase baseline while waiting. Opening available excludes outstanding cards, goal savings and protected cash. Closing liquid includes goal allocations because they stay in accounts. Monthly available saving equals recurring income less living expenses, scheduled loans, additional debt and new goal allocations. Changes in the protected reserve also change capacity. Each row adds back linked savings once. The final column reruns the purchase with the full remaining schedule at that date.
- Comparison highlights use exact Decimal minima for upfront, total cost, financing cost (interest plus fee) and payment, and maximum for post-purchase liquidity. Every tied option receives the same distinction. These rankings do not override affordability.

### Reproducing the reported numbers

The reported totals omit the original dated ledger, goal gaps, loan maturity and reserve assumptions. The following is one independently checked synthetic reconstruction. It demonstrates how the result can arise without establishing the original personal inputs.

On 31/12/2026 use ₹9,75,500 liquid, ₹50,000 income, ₹15,000 essential and ₹4,000 discretionary spending, ₹5,000 monthly existing loan payments for 36 months, ₹15,000 monthly toward an unrelated ₹5,64,000 goal, ₹4,00,000 fixed protection and six months of additional EMI protection. No cards or selected account restriction. This gives ₹26,000 before goals and ₹11,000 after goals. A dashboard recording ₹50,000 income and ₹17,500 net economic expenses has ₹32,500 surplus. Replacing expenses with ₹19,000 recurring costs subtracts ₹1,500, and budgeting the full ₹5,000 monthly loan cash payment subtracts another ₹5,000. The UI reconciles actual month-to-date ledger totals against current assumptions. The historical interest included in actual expenses is removed with those expenses before applying the full loan payment.

For a ₹10,00,000 car, ₹1,00,000 down, ₹5,000 fee and ₹9,00,000 financed at 10% for 36 months, the EMI is ₹29,040.47, the adjusted final payment ₹29,040.43 and total interest ₹1,45,456.88. Additional protection is ₹1,74,242.82. The initial debt share is 68.08%. The monthly deficit is ₹3,040.47 until the existing loan ends.

| Purchase month | Lowest protected cushion | When lowest |
| --- | ---: | ---: |
| 0 | −₹3,35,159.27 | Month 35 |
| 12 | −₹24,795.04 | Month 38 |
| 13 | ₹4,245.43 | Month 38 |
| 38 | ₹7,30,257.18 | Month 38 |

Independent integer-paise verification used income after living costs of ₹31,000 times elapsed months, less ₹5,000 times up to 36 elapsed months, goal contributions capped at ₹5,64,000, upfront cost, cumulative new instalments and the applicable protected reserve. The 31-month shortcut divides a future worst-case gap by today's fixed capacity. It misses the shifting overlap of payments, reserve release and the final ₹9,000 goal contribution in month 38. Month 13 (31/01/2028) is liquid but requires ₹69,930.81 over 23 deficit months before goals. The minimum equals ₹9,75,500 + 38 × ₹31,000 − 36 × ₹5,000 − ₹5,64,000 − ₹1,05,000 − 25 × ₹29,040.47 − ₹5,74,242.82. Month 38 (28/02/2030) is the first sustainable purchase with a 40-month search. The default 24-month search correctly reports no sustainable date.

### Coverage and goal examples

₹60,000 designated against ₹20,000 monthly obligations is three months. If ₹2,22,600 is accessible after holding cards and excluding earmarks, liquidity covers 11.13 months. These are separate measures. Savings & Goals caps funded reserves at liquid funds outside allocations and uses its own essential-spending and debt sources. The simulator additionally holds card debt and uses the recurring plan. At purchase it includes the proposed EMI in the denominator and displays both designated and accessible shortfalls. A months-based target can fall after an existing loan ends. A fixed target and designated protection stay in force.

For a ₹1,00,000 laptop with ₹23,000 linked, ₹20,000 down, ₹500 fee and zero interest, ₹20,500 goes upfront and ₹2,500 remains earmarked for subsequent payments. After repayment, ₹0 linked remains and ₹77,500 comes from other funding. Interest or other charges increase total funding needs. Any unused linked balance stays protected. Stopping a linked contribution releases only the remaining planned contribution, capped at the gap. It creates no cash inflow.

## API and storage

Firebase bearer authentication and existing ownership checks apply under `/api/v1/purchases`. Send financial fields in JSON bodies only. Use ISO dates, UUID references and decimal strings for money.

| Method and suffix | Contract |
| --- | --- |
| GET root | Current date, baseline values and sources, accounts, goals, commitments, warnings and owner's saved scenarios |
| POST /evaluate | Purchase input returns context and options with schedule, path, costs, decision, reasons, risks and actions. Missing data returns an empty option list and explanation. |
| PUT /saved/{uuid} | Insert inputs and a fresh assumptions snapshot. Duplicate owner key returns 409. |
| DELETE /saved/{uuid} | Remove only this owner's scenario. Inaccessible or missing references return 404. |

Purchase fields are name, category, priority (essential, planned, optional), price, planned, method (cash, emi, split), optional account and goal, down, rate, term, fee, charges, horizon, buffer, dti_limit and overrides. Use months, reserve, debt, essential, discretionary, income or liquid in overrides. Invalid combinations return 422. Provide rate and term together (1–600 months). Full EMI requires zero down. Split requires a positive down payment below price. Cash can include an optional financing quote.

Migration `0006_purchases` follows `0005_planning`. It adds only `sw_purchase_scenarios` with owner foreign key, composite owner/UUID key, JSONB inputs and assumptions, and creation time. No financial rows are copied or changed. Downgrade refuses destructive removal. Reopening restores inputs. Comparison recomputes against current data with the saved overrides. Update expired dates and archived references before reuse. Save a new variant to retain edits.

## Verification

The migration was tested in an isolated schema before upgrading Neon. TLS, SELECT 1, Alembic head and schema consistency passed. Public financial snapshots matched before and after migration and regression tests. The isolated API test compares every non-scenario table across evaluation, save, replay, cross-owner access attempts and deletion.

- Full Pytest with Neon integration and benchmarks passed 89 tests in 194.56 seconds, including all supplemental and 21 purchase cases. Purchase API 1.248 s. Warm dashboard p95 1.491 s, max 1.523 s and zero errors across 50 requests. First wave maximum 1.658 s. CSV 6.919 s and dashboard CPU 2.344 s. The existing 3 s dashboard and 60 s CSV targets passed. Simulator-only calculation for three options with a 24-month search and 36 instalments measured 10 ms median and 14.7 ms maximum over 25 runs. Two 120-month searches with 600 instalments peaked at 598.1 ms. These are local observations.
- Vitest passed 31 tests across six files. TypeScript, ESLint, Vite production build, Ruff and pip check passed. npm audit and pip-audit reported no known vulnerabilities.
- Independent integer-paise calculation with rational monthly rates verified ₹1,00,000 at 12% for 12 months produces ₹8,884.88 EMI, ₹6,618.53 interest, zero final balance and ₹1,07,118.53 total with a ₹500 fee. At zero interest ₹12,000 over 12 months costs ₹1,000 monthly.

- The tracked and non-ignored file scan checks configured secret values and common private key, provider token and credential-bearing database URL patterns. Both environment files are ignored.
- Playwright runs the shell suite and the authenticated suite with Chrome, Firebase Auth emulator and a disposable Neon schema. The authenticated flow covers all four chart selections, three financing options, suggested-date recalculation, a negative surplus, projection rows, deletion cancellation, save, reload, reopen, compare and delete. Prior regression coverage includes session recovery, ledger changes, imports, analytics drill-down, planning and repayments.

### Synthetic captures

[Deficit warning](verification/phase5b/lab-risk.png) · [Desktop](verification/phase5b/lab-1440.png) · [Tablet](verification/phase5b/lab-768.png) · [Mobile](verification/phase5b/lab-375.png) · [Dark theme](verification/phase5b/lab-dark.png)

Set `CAPTURE_PHASE5B=1` when running the existing identity browser harness to refresh the synthetic images under the workspace cache. Do not capture personal profiles.

## Manual acceptance

1. Sign in to a synthetic profile. Record balances, transactions, loans, goal progress and reserve. Open Financial Decision Lab from the sidebar.
2. Try an incomplete baseline. Check that unknowns are named. Supply explicit monthly estimates or zeros. Review sources and compare results after changing the estimates.
3. For a controlled example use ₹60,000 liquid, ₹50,000 income, ₹25,000 essentials, ₹15,000 discretionary, ₹40,000 reserve, no debt, cards, goals or fees. A ₹70,000 cash purchase has a ₹50,000 gap today. After three months ₹20,000 remains. At five months ₹40,000 remains, meeting the reserve with caution.
4. Try the financing examples above. Vary down payment, fees and term. Check final repayment, interest, debt share, reserve and surplus. Try zero income and invalid terms.
5. Link a funded goal, then remove the link. Verify other allocations stay protected. Select an account with insufficient cash. Inspect the warning and compare pooled funds.
6. Save a scenario, reload, reopen, change price and calculate. Compare the saved variant, then confirm deletion. Check dashboard and financial records against step 1. Switch themes and repeat on a narrow viewport.
