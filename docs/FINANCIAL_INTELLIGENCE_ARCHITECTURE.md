# Universal AI Financial Intelligence System — Architecture & Engineering Specification

This document covers the 11 deliverables of the **Universal AI Financial Intelligence Assistant** integrated inside **ICARUS OS** (`icarus/finance.py`, `icarus/finance_intelligence.py`, `icarus/db.py`, `icarus/server.py`, and `web/src/components/FinanceStudioView.tsx`).

---

## 1. Software Architecture
- **Offline-First & Local-First Kernel:** All ledgers, tax estimates, stress tests, portfolio analytics, and debt amortization engines execute locally in Python + SQLite WAL (`icarus.db`) with zero external telemetry.
- **Separation of Deterministic Math from Language Reasoning:** All financial formulas (Fisher inflation-adjusted real return, amortization, HHI concentration, Sharpe, Present/Future Value, DTI) run in deterministic numerical code (`UniversalFinancialIntelligenceEngine`), never approximated by LLM token generation.
- **Hybrid Operating Modes:**
  - **LOCAL MODE (Default):** Full multi-currency accounting, Persian bank SMS NLP parser, budgeting, debt strategies, stress tests, fraud/scam detection, education academy, and CSV/JSON backups.
  - **ONLINE MODE (Opt-In):** Reference FX/Gold rate updates, regulatory/research retrieval, and read-only external connectors.

## 2. Multi-Agent Interaction Design (`A` + `B..L`)
`A. Financial Intelligence Orchestrator` coordinates 11 domain agents over the unified longitudinal database:
- **B. Personal Finance Agent:** Cash-flow velocity, savings rate, recurring leak & outlier spend detection.
- **C. Budgeting Agent:** `50/30/20`, Zero-Based, and Irregular-Income buffer allocations.
- **D. Investment Research Agent:** Evaluates 5+ legal asset classes across 10 risk/return/liquidity/tax/inflation dimensions without return guarantees.
- **E. Portfolio Management Agent:** Asset weights, HHI concentration, volatility `σ`, estimated `MaxDD`, Sharpe ratio, drift detection, and gated rebalancing proposals.
- **F. Risk Management Agent:** Vulnerability index, DTI `%`, dynamic 4–9 month emergency reserve target, and 4 macro/personal stress tests.
- **G. Debt Management Agent:** Exact month-by-month `Avalanche` vs `Snowball` payoff comparison.
- **H. Tax Intelligence Agent:** Jurisdiction-aware (`IR` / `Global`) deductions, exemptions, progressive bracket estimation, and non-legal-advice guardrails.
- **I. Financial Research & Macro Agent:** Fisher real return & purchasing power preservation.
- **J. Financial Education Agent:** Structured financial literacy curriculum, exercises, and completion tracking.
- **K. Wealth Planning Agent:** Best / Base / Worst case inflation-adjusted real purchasing power (`PV`/`FV`) & `25x FIRE` modeling.
- **L. Fraud & Security Agent:** Ponzi/guaranteed-return/APK-phishing/seed-phrase scam scanner + transaction anomaly detector + Mandatory Explicit User Approval Gate.

## 3. Unified Longitudinal Database Schema (`icarus/db.py`)
- `finance_accounts` — Multi-currency (`IRT`, `IRR`, `USD`, `USDT`, `GOLD_18K`) asset/liability accounts.
- `finance_transactions` — Timestamped ledger entries with currency, source (`manual`, `sms_nlp`, `transfer`), and category.
- `finance_budgets` — Category limits and alert thresholds.
- `finance_bills_debts` — Recurring bills, receivables, and obligations synced with the ICARUS Task Radar.
- `finance_investments` — Holdings, cost basis, and mark-to-market valuation.
- `finance_goals` — Short-, medium-, and long-term capital targets.
- `finance_liabilities` — Detailed loans (`principal_balance_irt`, `annual_interest_rate_pct`, `minimum_payment_irt`, `remaining_months`, `source`, `data_confidence`).
- `finance_insurance_policies` — Health, life, and asset protection policies.
- `finance_tax_records` — Jurisdiction-tagged gross income, deductions, exemptions, and draft liability estimates.
- `finance_action_approvals` — Mandatory explicit user authorization queue (`pending_approval` -> `approved_executed` / `rejected`).

## 4. REST API & Slash Command Specifications (`icarus/server.py`)
- `GET /api/finance/dashboard` — Unified 12-indicator financial & intelligence snapshot.
- `POST /api/finance/council` & chat `/finance-council` — Run the 12-Agent Financial Intelligence Orchestrator.
- `POST /api/finance/transactions/smart-parse` & `/finance <text>` — Persian NLP & Bank SMS parser (`Rial -> Toman`).
- `POST /api/finance/liabilities` & `POST /api/finance/debt-strategies` — Liability CRUD & Avalanche vs Snowball simulator.
- `POST /api/finance/scenarios` — Best / Base / Worst case inflation-adjusted wealth & FIRE simulator.
- `POST /api/finance/tax` & `POST /api/finance/insurance` — Tax & insurance organizers.
- `POST /api/finance/fraud-check` — Scam, phishing, and Ponzi offer evaluator.
- `POST /api/finance/approvals` & `POST /api/finance/approvals/{id}/decide` — Explicit user authorization gate.
- `GET /api/finance/export.csv` & `GET /api/finance/backup.json` — Portable data export & backup.

## 5. Deterministic Financial Calculation Engine
- **Fisher Exact Real Return:** $r_{\text{real}} = \frac{1 + r_{\text{nominal}}}{1 + \pi} - 1$
- **Real Purchasing Power (Present Value):** $PV_{\text{real}} = \frac{FV_{\text{nominal}}}{(1 + \pi)^t}$
- **Loan Amortization & Payoff Simulation:** Exact monthly compounding $M = P \frac{r(1+r)^n}{(1+r)^n - 1}$ and iterative priority waterfalls (`Avalanche` sorted by descending APR vs `Snowball` sorted by ascending balance).
- **Portfolio Concentration & Risk:** $HHI = \sum w_i^2$, diversified $\sigma_p$, and Sharpe $\frac{E[R_p] - R_f}{\sigma_p}$.

## 6. Security & Privacy Architecture
- Zero storage or solicitation of banking passwords, card PINs, dynamic OTPs, or wallet seed phrases.
- Read-only autonomous analysis by default; mutating commitments pass through `finance_action_approvals` and tamper-evident SHA-256 hash-chained `audit_logs`.

## 7. UI & 12-Indicator Dashboard (`FinanceStudioView.tsx`)
Displays Net Worth, Monthly Income, Monthly Expenditure, Savings Rate, Available Liquidity, Debt/DTI, Portfolio Value & Sharpe/MaxDD, Goal Progress, Upcoming Obligations, Vulnerability/Stress Tests, Fraud Scanner, and Multi-Agent Insights.

## 8. Integration Specifications
- Native Persian Bank SMS & natural-language ingestion; portable CSV ledger and JSON longitudinal backup; extensible read-only connector hooks via `icarus/connectors.py`.

## 9. Testing & Validation Framework
- Automated end-to-end verification in `tests/test_icarus_v2.py` validating Rial-to-Toman SMS parsing, Fisher real return accuracy, Avalanche interest savings over Snowball, Scam/Ponzi detection, Explicit Approval gating, and 12-Agent Orchestrator synthesis.

## 10. Deployment Documentation
```bash
# Local privacy-first startup
.venv/bin/icarus up --host 0.0.0.0 --port 8000
```

## 11. Phased Development Roadmap
1. **Phase 1 (Completed):** Multi-currency ledger, Persian SMS parser, budgets, bills, portfolio PnL, goals.
2. **Phase 2 (Completed):** 12-Agent Orchestrator, Fisher real-return wealth scenarios, Avalanche/Snowball debt engine, Stress tests, Tax/Insurance organizers, Fraud/Phishing shield, and Explicit Approval Gate.
3. **Phase 3 (Next):** Read-only Open Banking / brokerage statement CSV/PDF auto-import with conflict resolution and encrypted cloud-drive snapshot sync.
