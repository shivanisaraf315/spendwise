# Phase 7 · Predictive financial analytics

Open [Analytics → Forecasts & risks](http://localhost:5173/analytics/forecast). This view covers all accounts in the signed-in profile. It is independent of retrospective Analytics filters. Choose one, three or six **full calendar months** starting next month. The open month is intentionally a gap between recorded and forecast expenses.

## Scope and architecture

F30–F35 cover monthly estimates, cash flow, forecast budget warnings, financial risk, anomaly review and ranked comparisons. Forecast warnings are scoped to the selected window. The Phase 6 bell retains its existing active-activity and scheduled-payment rules. No polling, forecast storage, external AI, push or ledger writes are required.

- `GET /api/v1/forecast?horizon=3` accepts 1, 3 or 6. Invalid horizons return 422. The Firebase owner dependency and ledger repository enforce the verified identity. No client-supplied owner or ledger is accepted.
- `backend/app/forecast/repository.py` reads an owner snapshot within one transaction. It combines ledger balances, linked bill events, active schedules, planning summaries, budgets and preferences. Estimation runs after the transaction closes. Simulations and profile income estimates are excluded.
- `models.py` fits the series, `review.py` evaluates unusual activity and `service.py` combines commitments, cash and savings. Money stays in Decimal and is rounded half up to paise with the existing planning service. API amounts are decimal strings, dates are ISO and unavailable values are null.
- The response includes history, expense and income model evidence, monthly outcomes, categories, opening adjustments, dated obligations, goal timing, alerts and review items. React Query keys include owner and horizon. The lazy React route under `frontend/src/features/forecast` uses the common Plotly component with accessible tables. Dashboard requests do not run the forecast.
- Neon stays at `0008_budgets`. No migration, new dependency or credential change is needed.

## History and selection

Read up to 48 closed months in the profile timezone. Each series uses the contiguous suffix ending last month with at least one relevant posting in each month. A missing month breaks that series. An observed net zero, including an offsetting refund, is valid. Income, economic spending and each category have independent coverage. Closed observed months are assumed complete. SpendWise cannot infer unrecorded activity, a true zero without postings, or the completeness of a partial import.

| Consecutive months | Available method |
| --- | --- |
| 0–2 | No statistical value. Show recorded history, existing schedules, opening adjustment and planned goal dates where available |
| 3 | Exploratory median only |
| 4–8 | Median, last month, expanding mean and trailing three-month mean |
| 9–35 | Also compare least-squares trend with at least six training observations |
| 36–48 | Also compare the same calendar month last year with at least two years of training |

The open month is excluded because a partial month can understate normal activity. Model comparisons begin at four consecutive observed closed months (one historical check). Five months give two checks. Six enable the separate comparison of two three-month averages, with a 10% minimum change for a displayed pattern. The interface flags one to three holdouts as limited validation because a single unusual month can materially change selection. This warning applies to the actual check count, including the three checks at nine months when linear trend first enters.

Each roll uses months before the target only. Compare candidates on identical one-month holdouts, up to the latest twelve. Use the earliest training size of three or six subject to the table. At prediction time, refit on the full eligible suffix. The naive baseline repeats the last closed month. The median repeats the middle observation or midpoint of the middle pair. Both assume the same level in each future month. Mean models also repeat a fixed average. Linear trend advances by month and seasonal naive retrieves the corresponding prior-year value. Scheduled costs can vary even when the underlying estimate is flat. Bound future income and spending below at zero. A negative recorded expense remains visible in history.

Choose lowest mean absolute error, then lowest root mean squared error. Exact ties retain the first candidate in table order. For observed y and error e = estimate − y, MAE = mean(|e|), RMSE = √mean(e²) and WAPE = 100 × sum(|e|) / sum(|y|). WAPE is unavailable for zero total magnitude. These are model-selection errors on historical components with current ledger classifications, before adding future schedules. They are not independent test-set estimates or six-month accuracy claims. No calibrated prediction interval is shown because at most twelve one-step errors are available. No heavier model or numerical library is required for these short univariate series.

The comparison of two consecutive three-month averages appears only after six observations and a change of at least 10% relative to a nonzero earlier average. It describes a recent difference. Annual recurrence is reported only if the seasonal candidate wins. One-off events can still distort results.

## Financial reconciliation

1. Recorded net expenses equal purchases less linked principal and posting-month refunds. Internal transfers, card settlements and savings allocations do not consume spending. Manual and imported activity use identical rows.
2. Fit unscheduled costs excluding paid bill links, their refunds and loan payments. Use the next unpaid schedule, including partial EMI balances, once. Respect skipped, paused, archived and ended bills. An exact account, category and normalized bill-name match in all three latest closed months removes the median recurring amount from the fitted base before scheduling. This adjustment occurs after validation. Renamed bills or irregular unlinked purchases can still overlap. Link existing expenses for the most reliable result.
3. Total income uses the complete income series including variable receipts. A source with matching account, category and description across three months and maximum at most 1.10 times minimum contributes its median to a descriptive recurring estimate. Never add this separately to total income.
4. Opening estimate = active liquid balances today − outstanding positive card balances − all unpaid bills and instalments before next month, including overdue amounts. Assume no other open-month activity. Next-month balances can differ if payments, new activity or card settlement dates change. Missing active liquid accounts block balance projections.
5. Outflow = adjusted unscheduled expenses + bills + full EMI. Economic expenses use interest in place of full EMI. When only fixed payments are available, cash uses the remaining payment count and economic spending stays unavailable for affected months. Future card purchases settle in the purchase month. Closing = opening + income − outflow. Each closing is the next opening. Negative flow and negative closing are separate warnings.
6. Monthly and category forecasts strictly above that month's active limit show the excess when budget alerts are enabled. A budget is a comparison, never a debit. Independent category estimates may differ from the total and are never added to it. Rank warnings by INR gap. Overlapping gaps should not be summed.
7. Capacity = max(0, net cash flow). Limit new earmarks by available liquid funds after existing protected goals and reserve designations. Fund the configured reserve contribution first up to target, then goals by priority and deadline up to planned monthly amounts and remaining gaps. Earmarks stay in cash. Compare modeled contribution anniversaries to deadlines, clipping from the original day at short month ends. A completion beyond the horizon remains unresolved. The existing planned-rate date is shown separately.
8. Reserve funding is capped by nonnegative liquid cash after protected goals. Divide by planning's current essential plus debt outflows for coverage in months. Missing or zero denominator suppresses coverage. Below-target warnings require a defined target. Cash projections use monthly totals and do not guarantee liquidity within a month.

### Monthly breakdown

Expand Calculation breakdown in Cash flow. Each monthly API object includes opening, unscheduled, bills, emi, principal, interest, expenses, income, outflow, capacity and closing. The server supplies Decimal results directly. Forecast expenses = unscheduled spending + bills + interest. Cash outflow = forecast expenses + principal, equivalently unscheduled spending + bills + total EMI. Unknown splits leave principal, interest and economic expenses unavailable while preserving total cash outflow. Savings capacity is a description of positive net flow and is never deducted twice. Each closing amount becomes the next opening. The overlap explanation appears only for a positive matching amount.

## Activity review

Evaluate each non-EMI purchase or income receipt against up to 100 earlier observations of the same category and direction, with at least ten required. The amount cutoff is the greater of 4.4478 × median absolute deviation and 50% of the absolute median. Flag upward purchase deviations or downward income deviations strictly above that cutoff. The relative floor handles identical samples. Same-day ordering uses the transaction key. A possible duplicate also requires matching day, account, type, category, amount and nonempty normalized description.

For the last three closed months, compare net category totals and purchase frequency to at least three observed prior months in the previous six, requiring ten prior postings. The same robust threshold applies. Show up to 30 recent suggestions. Dismissal is local to the current view. Suggestions are prompts to check records, never determinations of fraud.

## Verification and examples

The synthetic sequence ₹100, ₹120, ₹90, ₹130, ₹110, ₹170 gave three rolling checks. The selected mean produced ₹120.00 for the next month.

| Model | MAE | RMSE | WAPE |
| --- | ---: | ---: | ---: |
| Expanding mean | ₹28.89 | ₹37.91 | 21.14% |
| Median | ₹30.00 | ₹38.73 | 21.95% |
| Three-month mean | ₹30.00 | ₹37.96 | 21.95% |
| Last month | ₹40.00 | ₹43.20 | 29.27% |

A separate linked-payment fixture had ₹1,000 liquid, ₹20 card debt, ₹300 income, ₹80 variable net expenses, a ₹60 bill and a ₹50 EMI with ₹5 interest. Economic expenses were ₹145, cash outflow ₹190 and projected closing ₹1,090. A skipped bill contributed nothing the following month.

Nine labeled boundary examples with ten identical ₹100 prior purchases produced four true positives, five true negatives, zero false positives and zero false negatives. Precision and recall were both 4/4 on this small synthetic rule check only. Tests also cover repeated entries, frequency spikes, income reductions, missing months, zero WAPE denominator, trend reversal, seasonal data and unknown interest.

The isolated dashboard check used ten concurrent owners with 5,000 synthetic rows each. First wave maximum 1.401 s, warm p95 1.450 s and maximum 1.451 s across twenty warm requests. The small six-month forecast API check took 1.907 s. These measurements exclude browser paint and sleeping compute. The CSV benchmark was intentionally skipped.

The initial Neon-enabled backend suite passed 125 tests with one combined load benchmark skipped. At finalization, all 19 targeted forecast tests passed with Neon enabled, including model eligibility boundaries and opening-to-closing reconciliation. The default run passed 126 with ten opt-in skips. These counts overlap. The owner isolation test compared all disposable application tables before and after forecast reads. Live checks confirmed TLS verify-full, SELECT 1, rejection of unauthenticated access and no Alembic drift.

Vitest passed 49 tests. Both Playwright suites passed, including forecast views at 375, 768 and 1440 pixels, all horizons and both themes. Ruff, pip check, TypeScript, ESLint, production build, npm audit, pinned dependency pip-audit and the credential scan passed. Vite advised that the 501.56 kB main chunk exceeds 500 kB before compression.

## Quick review

1. Open Analytics → Forecasts & risks. Compare one, three and six months and inspect Methods for coverage, baseline errors or the explanation of missing history.
2. Check one month in Cash flow against scheduled payments, then inspect Savings and Review. Dismissing a suggestion leaves the ledger unchanged.
