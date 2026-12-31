# Phase 5C · Financial stress testing and recovery

Starting checkpoint `1e459563706e14b3f8e498e8b2cf2e5e611f222e`. The Financial Decision Lab provides [Purchase Simulator](http://localhost:5173/decision-lab) and [Financial Stress Test](http://localhost:5173/decision-lab/stress). F28 and stress comparisons under F29 follow SRS BR-08. No Gemini, forecasting model or paid integration is involved.

## Scenarios

A named plan contains 1–12 events and a 1–120 month outlook. Cards set the first event. Add events for overlaps and sequences. Values are INR decimal strings. Percentages refer to the existing amount. Event amounts describe incremental changes.

| Event | Interpretation |
| --- | --- |
| Job loss | Label the source. Lose a percentage of that monthly source, defaulting to total recurring income. Add replacement income during unemployment and one severance receipt. Afterward use the provided total income or return to the previous level. |
| Salary reduction | A fixed monthly cut or a percentage of recurring income, until the specified duration expires or ongoing. |
| Medical | Immediate and/or monthly cost. A dated reimbursement offsets eligible costs once. It cannot exceed the initial cost plus completed recurring periods. A payment outside the horizon has no effect within it. |
| Rent or living costs | The current cost must already fit within essentials. Add only the specified increase or percentage of that cost. Temporary or ongoing. |
| Family support | A one-time cost, recurring support or both. |
| Additional EMI | Enter a new fixed cash payment or principal, annual percentage and remaining instalments. The Phase 5A reducing-balance schedule rounds interest monthly and corrects the final payment. No loan proceeds are inferred. |
| Custom | Name the event. Enter a signed change in monthly income, essential costs or debt and/or a positive one-time cost. Negative debt changes can reduce estimates only. |

One income-changing event per cycle prevents overlapping reductions. A combined custom change can represent multiple lost sources. Overlapping events of the same type require distinct names. Negative income, negative recurring essentials and removal of tracked commitments are rejected. Explicit zeros are distinct from absent baseline values.

## Financial baseline and chronology

The purchases repository loads an authenticated snapshot. Shared `prepare_plan` reconciles eligible bank/wallet balances, active goals, tracked loans, outstanding cards, the emergency plan and monthly assumptions. Refer to [Phase 5B](PHASE5B.md) for the closed-month median and profile fallback. The user may override assumptions locally. Recorded account balances remain authoritative when present. Missing income, living costs, debt, liquidity or reserve policy block evaluation. A separately editable reserve designation describes a subset of liquid savings. The reserve target is the fixed target or configured months times mandatory costs. It is separate from the funded amount.

The Python stress module separates input validation, event processing, funding, assessment, API routes and SQLAlchemy metadata. No request accepts a user ID. The simulator uses Decimal with half-up rounding to ₹0.01 and the planning calendar helper. Each cycle starts at today's calendar anniversary in the account time zone and ends immediately before the next anniversary. Clip month ends independently, e.g. 31 January → 28 February → 31 March in 2026. A recurring event affects its entire starting cycle without partial-month proration. End dates fall at the start of the first unaffected cycle. Events can extend beyond the projection.

1. Protect existing goal allocations before computing available cash. A release applies only to explicitly selected goals in the adjusted copy. Designated reserve equals the smaller of accessible funds and the designation. Unallocated funds equal accessible cash less that reserve. These two pools sum to accessible cash.
2. Apply one-off compensation at the cycle opening, settle outstanding cards once in cycle one, then process dated immediate expenses and reimbursements in order. Receipts precede costs on the same day. A later reimbursement cannot erase an earlier unpaid event.
3. Group scheduled repayments by due cycle, with overdue amounts in the first cycle. Add only the portion of total estimated monthly debt above tracked payments. Tracked payments end with their schedules. Use cash obligations including principal. Principal is not economic spending. New calculated EMI interest is disclosed inside the payment. Fixed payments without a principal split remain cash-only. Do not repeat card purchases, internal transfers or linked loan spending in the recurring baseline.
4. Recurring cash flow equals stressed income including freelance income minus adjusted essential and discretionary costs, existing debt and additional commitments. Essential costs and debt take precedence over optional spending. Monthly net adds one-off receipts and reimbursement and subtracts immediate costs and outstanding cards. Monthly burn is the positive magnitude of negative net flow. Recurring deficit excludes one-off items.
5. Spend unallocated funds first, then the funded reserve. Uncovered charges accumulate as unpaid obligations. Cash is never negative. Positive flows clear arrears first, then replenish the designation. Apply available goal contributions in deadline order, capped at the remaining target. A pause suspends only selected contributions. Contributions and refills move cash within liquid savings. Closing liquid balance equals opening liquid plus net flow plus the change in unpaid obligations. Protected funds equal remaining reserve plus goal balances.
6. Report the highest unpaid amount, including intermediate dated costs, as extra opening funding needed for the observed path holding contributions fixed. Restoring the emergency target is a separate measure. Reserve coverage equals funded reserve divided by monthly essential costs and debt. Zero mandatory costs yield unavailable coverage.

Runway counts complete cycles plus available funds divided by a recurring deficit at the first uncovered cycle. For immediate costs it uses the elapsed fraction of that cycle. Day-specific shocks settle before the recurring net. The first recurring gap date is the affected cycle end, not an exact payroll failure date. Exact exhaustion can occur without arrears. If no shortfall occurs, report through the horizon. Unallocated runway stops at the first need for reserve or external funding. The adjusted comparison also reruns the plan without releasing any savings. Gross reserve draws can exceed opening reserves after refills.

## Risk and recovery

Apply the first matching rule. Missing information blocks projection. Any unpaid obligation is critical. An ending recurring deficit or cycle-end permitted cash at or below the chosen liquidity warning level is high risk. The default level is zero. Otherwise using reserves triggers emergency reserves required. Goal delays, a reserve target gap or negative monthly net or recurring flow indicate manageable with adjustments. Other cases are stable within the tested horizon. No score, income growth, new borrowing, skipped debt or automatic use of unrelated goals is assumed.

After the last finite event, find the first cycle with each milestone separately. Check income at least equal to normal, strictly positive recurring flow, zero arrears, reserve at least its pre-event level, goal allocations caught up to their scheduled path and total liquid funds restored. Full recovery requires all conditions together. An ongoing event or an outlook ending before a qualifying cycle has no observed full recovery. Goal completion compares scheduled monthly contributions with achievable funding. A delay can remain unresolved after income returns.

The adjusted path supports a revised event copy, discretionary reductions, lower recurring living costs, temporary freelance income, a one-off payout, contribution pauses and immediate selected releases. Changes start with the first shock for the selected duration or through the event period. Adjust event terms to change severance, unemployment duration or insurance timing. The comparison lists incremental effects in application order. Positive deltas indicate extra runway, smaller deficits or arrears, fewer reserve draws and earlier recovery. Combined effects can depend on order. No recovery speed comparison is shown without two observed recovery dates.

### Reading the final report

- “Funded for all 12 months” means no unpaid obligations arose within a 12-month projection. It includes exact exhaustion on the final day and makes no claim about later months.
- The Normal path shows “No recovery needed” when it has no negative net or recurring cash flow, unpaid costs, reserve draws or goal slippage. A pre-existing cash deficit still receives a risk assessment. “No arrears incurred” applies only when no unpaid obligation occurred, including temporary gaps cleared within a cycle.
- Goal dates use the next contribution anniversary, matching Savings & Goals. A cycle starting 31 January 2026 closes 27 February. Its contribution is credited on 28 February. Pausing for one month can move completion to 31 March. In leap year 2028 that first anniversary is 29 February. Already funded goals start complete unless explicitly released. No projected date is assigned beyond the outlook.
- Gross reserve draws sum all withdrawals. Closing reserve equals opening reserve minus draws plus refills. After a ₹20,000 withdrawal and ₹25,000 surplus, the reserve refills and ₹5,000 remains free. A second ₹20,000 expense draws only ₹15,000 more. Gross draws total ₹35,000 even if the final reserve is fully restored.
- Labelled Normal, Stressed and Adjusted cards use blue, amber and green accents. Warning colours apply to negative cash flow and positive deficit magnitudes. The minimum calculated contrast across checked card and warning text/background pairs was 5.78 to 1 in the two themes.

## API and database

Use Firebase bearer authentication under `/api/v1/stress`. No financial request data goes into query strings. All endpoints use the existing authenticated owner repository. Migration `0007_stress` adds only `sw_stress_scenarios`, with composite owner UID and UUID primary key, foreign key to `sw_users`, JSONB inputs and source assumptions, and a server timestamp. It follows `0006_purchases`. Downgrade refuses destructive removal. Saved scenarios never create transactions, loan payments, goal changes or profile edits.

| Endpoint | Contract |
| --- | --- |
| GET root | Current assumptions, sources, goals, eligible accounts, commitments and owner's saved plans |
| POST /evaluate | JSON with name, horizon, events, optional alternative events, overrides, designated reserve, buffer and adjustment. Returns context, normal, stress and adjusted paths, combined changes and incremental impacts. Missing data returns the context and missing keys. |
| PUT /saved/{uuid} | Validate the same input, store a new snapshot and inputs. Duplicate keys return 409. |
| DELETE /saved/{uuid} | Remove the owner's hypothetical plan after UI confirmation. Missing or foreign IDs return 404. |

Each event uses kind, name, ISO start date and months. A null duration is allowed for ongoing salary, rent and custom events. See `backend/app/stress/schemas.py` for type-specific fields. Invalid requests return 422. Reopen restores inputs, not financial records. Recalculate and Compare use current records with saved overrides. Update expired dates and stale goals first. Save an edited variant under a new ID.

## Independent reference and acceptance

1. Use an isolated synthetic profile with ₹1,20,000 liquid, including ₹60,000 designated. Set reserve target ₹60,000, income ₹50,000, essential expenses ₹15,000, discretionary ₹5,000, monthly debt ₹5,000 and no other commitments.
2. Choose full job loss today, six months, zero replacement and no severance. Run six months. Cash needed is ₹25,000 × 6 = ₹1,50,000. Unallocated funds cover 2.4 months. Total permitted runway is ₹1,20,000 ÷ ₹25,000 = 4.8 months. Month-end liquid balances are ₹95,000, ₹70,000, ₹45,000, ₹20,000, ₹0 and ₹0. Month 5 has ₹5,000 unpaid. Month 6 has ₹30,000 unpaid.
3. Cut discretionary expenses by 100%. Monthly need becomes ₹20,000. Six months consume ₹1,20,000 exactly, leaving no unpaid obligations. Extend to twelve months. Without adjustments income returns in month 7, arrears clear in month 8 and opening liquidity returns in month 12.
4. Combine a medical event and delayed insurance. Inspect initial shortfall, reimbursement, reserve and cash-flow markers. Add a fixed or calculated EMI and check payment completion. Test ongoing rent, temporary salary reduction, zero funds and missing assumptions.
5. Pause a goal and separately test releasing it. Compare protected runway, expected and actual goal dates. Save, reload, reopen, edit and compare, then cancel and confirm deletion. Verify accounts, dashboard, purchase scenarios and plans are unchanged.
6. Switch between lab pages. Verify charts, keyboard controls, narrow layouts and both themes. The monthly table scrolls within its own region.

## Limits

The simulation models whole recurring cycles, not daily payroll or interest on arrears. It assumes unchanged rates and no investment returns. It cannot verify whether a named obligation duplicates a real-world payment, so enter only additional costs. Estimates, timing and protected-fund choices materially affect the outcome. Results are planning illustrations and do not constitute financial advice.

## Verification record

The additive migration was exercised inside a temporary Neon schema with a synthetic insert and rolled back before upgrading the application. Alembic reported head 0007_stress and no drift. TLS and SELECT 1 passed. The first full run encountered database connection failures and a browser timeout. After connectivity returned, the two interrupted schemas were checked against the exact test metadata and synthetic identities before cleanup. The complete rerun compared public rows before and after testing, with no changes and no remaining test schemas.

- Final refinement checks passed 39 targeted purchase and stress cases including Neon integration and 37 frontend tests. The separate default backend run passed 99 cases with eight opt-in checks skipped. Counts overlap. The earlier performance benchmarks were retained because these refinements affect reporting and dates.
- Before final refinements, Pytest with Neon integration and benchmark options passed 104 tests including 15 new stress cases. Vitest passed 34 tests in seven files. Both Playwright suites passed with isolated data and Firebase Auth emulator. The browser flow combined job loss and medical costs, applied mitigation, checked six chart views, toggled layouts and themes, saved and reloaded, edited, compared, cancelled deletion, confirmed deletion and returned to purchases.
- TypeScript, ESLint, Ruff, Vite production build and pip check passed. npm audit and pip-audit reported no known vulnerabilities. The credential scan found no configured secret or common key matches.
- The stress API took 1.204 s in the integration fixture. Purchase API took 1.233 s. Dashboard warm p95 was 1.644 s with zero errors across 50 requests. CSV took 5.285 s. These met the existing 3 s dashboard and 60 s CSV targets. A separate local check reconciled 7,200 monthly rows across 100 synthetic 24-month plans including the three paths. Median calculation plus encoding was 7.94 ms. These are observations from one environment.
- Set `CAPTURE_PHASE5C=1` in the existing identity emulator harness for updated synthetic captures. [Desktop](verification/phase5c/stress-1440.png) · [Tablet](verification/phase5c/stress-768.png) · [Mobile](verification/phase5c/stress-375.png) · [Dark](verification/phase5c/stress-dark.png)
