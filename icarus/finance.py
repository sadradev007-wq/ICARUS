from __future__ import annotations

import csv
import io
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from .config import IcarusSettings, utc_now_iso
from .db import IcarusDB
from .finance_intelligence import UniversalFinancialIntelligenceEngine
from .jalali import describe_date, parse_persian_natural_date
from .policy import CapabilityPolicyEngine, PolicyTier
from .tasks import UnifiedTaskAndDagEngine

PERSIAN_DIGITS_TRANS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

EXPENSE_CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "خوراک و سوپرمارکت": ("سوپرمارکت", "میوه", "نان", "رستوران", "کافه", "غذا", "اسنپ فود", "اسنپ‌فود", "پروتئین", "قهوه", "خرید روزانه"),
    "مسکن و قبوض": ("اجاره", "شارژ ساختمان", "برق", "گاز", "آب", "اینترنت", "تلفن", "قبض", "رهن"),
    "حمل‌ونقل و خودرو": ("اسنپ", "تپسی", "بنزین", "مترو", "تاکسی", "سرویس خودرو", "بیمه خودرو", "پرواز", "بلیط"),
    "سلامت و درمان": ("داروخانه", "پزشک", "آزمایشگاه", "دندانپزشکی", "باشگاه", "مکمل", "ویزیت", "درمان"),
    "تکنولوژی و ابزار کار": ("سرور", "ابری", "هاست", "دامنه", "اشتراک", "اپن‌روتر", "لپتاپ", "سخت‌افزار", "کتاب", "دوره"),
    "اقساط و بدهی": ("قسط", "وام", "کارت اعتباری", "تسویه"),
    "تفریح و پوشاک": ("لباس", "کفش", "سینما", "سفر", "هدیه", "کادو"),
}

INCOME_KEYWORDS = ("واریز", "حقوق", "درآمد", "پروژه", "سود", "فروش", "پاداش", "دریافتی", "کارفرما")


class PersonalFinanceAndWealthEngine:
    """
    Comprehensive Personal Finance, Multi-Currency Wallets, Smart Persian SMS/Text Ledger,
    50/30/20 Budgets, Bills/Installments/Debts, Investment Portfolio & Wealth Runway OS.
    """

    def __init__(
        self,
        db: IcarusDB,
        settings: IcarusSettings,
        policy: CapabilityPolicyEngine,
        tasks: UnifiedTaskAndDagEngine,
    ) -> None:
        self.db = db
        self.settings = settings
        self.policy = policy
        self.tasks = tasks
        self._ensure_fx_rates()
        self.intelligence = UniversalFinancialIntelligenceEngine(db, settings, policy, tasks, self)

    def _ensure_fx_rates(self) -> dict[str, float]:
        default_rates = {
            "IRT": 1.0,           # تومان (واحد پایه)
            "IRR": 0.1,           # ریال -> تومان
            "USD": 82000.0,       # نرخ مرجع قابل تنظیم توسط کاربر
            "USDT": 82200.0,
            "GOLD_18K": 5850000.0,
        }
        stored = self.db.get_setting("finance_fx_rates")
        if not stored:
            self.db.set_setting("finance_fx_rates", default_rates)
            return default_rates
        return {**default_rates, **stored}

    def update_fx_rates(self, rates_patch: dict[str, float]) -> dict[str, float]:
        rates = self._ensure_fx_rates()
        for k, v in rates_patch.items():
            if v and v > 0:
                rates[k.upper()] = float(v)
        self.db.set_setting("finance_fx_rates", rates)
        return rates

    def to_irt(self, amount: float, currency: str) -> float:
        rates = self._ensure_fx_rates()
        return round(float(amount) * float(rates.get(currency.upper(), 1.0)), 0)

    def seed_demo_if_empty(self) -> None:
        if self.db.query_one("SELECT id FROM finance_accounts LIMIT 1"):
            self.intelligence.seed_extended_demo_if_empty()
            return
        today = datetime.now(timezone.utc).date()
        now = utc_now_iso()

        # 1. Seed Multi-Currency Accounts
        acc_main = self.create_account("کارت روزمره (بلوبانک / ملت)", "card", "IRT", 38_500_000, institution="بانک ملت")
        acc_save = self.create_account("صندوق پس‌انداز درآمد ثابت", "savings", "IRT", 145_000_000, institution="کارگزاری")
        self.create_account("کیف‌پول ارزی / تتر", "crypto_fx", "USDT", 650.0, institution="Self-Custody")

        # 2. Seed Monthly Category Budgets (Toman)
        default_budgets = {
            "خوراک و سوپرمارکت": 12_000_000,
            "مسکن و قبوض": 18_000_000,
            "حمل‌ونقل و خودرو": 4_500_000,
            "سلامت و درمان": 4_000_000,
            "تکنولوژی و ابزار کار": 5_000_000,
            "تفریح و پوشاک": 4_500_000,
        }
        for cat, lim in default_budgets.items():
            self.set_budget(cat, lim)

        # 3. Seed Realistic Transactions
        self.add_transaction(
            tx_type="income",
            category="حقوق و پروژه",
            amount=62_000_000,
            currency="IRT",
            account_id=acc_main["id"],
            title="دریافتی پروژه مهندسی نرم‌افزار و حقوق ماهانه",
            tx_date=(today - timedelta(days=5)).isoformat(),
            adjust_account=False,
        )
        self.add_transaction(
            tx_type="expense",
            category="مسکن و قبوض",
            amount=14_500_000,
            currency="IRT",
            account_id=acc_main["id"],
            title="اجاره و شارژ ماهانه",
            tx_date=(today - timedelta(days=4)).isoformat(),
            adjust_account=False,
        )
        self.add_transaction(
            tx_type="expense",
            category="خوراک و سوپرمارکت",
            amount=3_850_000,
            currency="IRT",
            account_id=acc_main["id"],
            title="خرید هفتگی سوپرمارکت، پروتئین و میوه",
            tx_date=(today - timedelta(days=2)).isoformat(),
            adjust_account=False,
        )
        self.add_transaction(
            tx_type="expense",
            category="تکنولوژی و ابزار کار",
            amount=1_650_000,
            currency="IRT",
            account_id=acc_main["id"],
            title="تمدید سرور لینوکس و شارژ API مدل‌ها",
            tx_date=today.isoformat(),
            adjust_account=False,
        )

        # 4. Seed Upcoming Bills, Installments & Receivables
        self.add_bill_or_debt(
            kind="installment",
            title="قسط تسهیلات تجهیز استودیو",
            counterparty="بانک سامان",
            amount_irt=5_400_000,
            due_date=(today + timedelta(days=3)).isoformat(),
            recurrence="monthly",
        )
        self.add_bill_or_debt(
            kind="subscription",
            title="اشتراک اینترنت فیبر نوری و کلود",
            counterparty="اپراتور زیرساخت",
            amount_irt=890_000,
            due_date=(today + timedelta(days=6)).isoformat(),
            recurrence="monthly",
        )
        self.add_bill_or_debt(
            kind="receivable",
            title="فاز دوم تسویه مشاوره فنی",
            counterparty="شرکت کارفرما",
            amount_irt=18_000_000,
            due_date=(today + timedelta(days=8)).isoformat(),
            recurrence="once",
        )

        # 5. Seed Investments & Savings Goals
        self.upsert_investment("GOLD18", "صندوق طلای عیار / طلا ۱۸ عیار", "gold", 14.5, 5_100_000, 5_850_000)
        self.upsert_investment("TECH-ETF", "صندوق سهامی پیشرو", "equity", 1200, 24_500, 28_900)

        self.create_goal("تکمیل صندوق ذخیره اضطراری ۶ ماهه", 240_000_000, current_amount_irt=145_000_000, target_date=(today + timedelta(days=120)).isoformat())
        self.create_goal("ارتقای ورک‌استیشن محلی هوش مصنوعی (GPU)", 95_000_000, current_amount_irt=38_000_000, target_date=(today + timedelta(days=75)).isoformat())
        self.intelligence.seed_extended_demo_if_empty()

    # ---------------- Accounts & Wallets ----------------

    def create_account(
        self,
        name: str,
        account_type: str = "card",
        currency: str = "IRT",
        balance: float = 0.0,
        *,
        institution: str = "",
        is_asset: bool = True,
    ) -> dict[str, Any]:
        aid = f"ACC-{uuid.uuid4().hex[:8]}"
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO finance_accounts (id, name, account_type, currency, balance, institution, is_asset, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (aid, name.strip(), account_type, currency.upper(), float(balance), institution.strip(), int(is_asset), now, now),
        )
        return self.db.query_one("SELECT * FROM finance_accounts WHERE id = ?", (aid,)) or {}

    # ---------------- Transactions & Smart Persian SMS/NLP Parser ----------------

    def add_transaction(
        self,
        *,
        tx_type: str,
        category: str,
        amount: float,
        currency: str = "IRT",
        account_id: Optional[str] = None,
        title: str,
        merchant_or_party: str = "",
        notes: str = "",
        tx_date: Optional[str] = None,
        source: str = "manual",
        adjust_account: bool = True,
    ) -> dict[str, Any]:
        if amount <= 0:
            raise ValueError("مبلغ تراکنش باید بزرگ‌تر از صفر باشد.")
        tid = f"TX-{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        d_iso = tx_date or datetime.now(timezone.utc).date().isoformat()

        if not account_id:
            first_acc = self.db.query_one("SELECT id FROM finance_accounts WHERE currency = ? LIMIT 1", (currency.upper(),))
            if not first_acc:
                first_acc = self.db.query_one("SELECT id FROM finance_accounts LIMIT 1")
            account_id = first_acc["id"] if first_acc else None

        self.db.execute(
            """
            INSERT INTO finance_transactions
            (id, tx_date, tx_type, category, amount, currency, account_id, title, merchant_or_party, notes, source, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tid,
                d_iso,
                tx_type,
                category.strip(),
                float(amount),
                currency.upper(),
                account_id,
                title.strip(),
                merchant_or_party.strip(),
                notes.strip(),
                source,
                now,
            ),
        )

        if adjust_account and account_id:
            acc = self.db.query_one("SELECT * FROM finance_accounts WHERE id = ?", (account_id,))
            if acc:
                delta = float(amount) if tx_type == "income" else -float(amount)
                if acc["currency"] != currency.upper():
                    acc_irt = self.to_irt(acc["balance"], acc["currency"]) + (
                        self.to_irt(amount, currency) if tx_type == "income" else -self.to_irt(amount, currency)
                    )
                    rates = self._ensure_fx_rates()
                    new_bal = round(acc_irt / rates.get(acc["currency"], 1.0), 4)
                else:
                    new_bal = round(float(acc["balance"]) + delta, 4)
                self.db.execute(
                    "UPDATE finance_accounts SET balance = ?, updated_at = ? WHERE id = ?",
                    (new_bal, now, account_id),
                )

        return self.db.query_one("SELECT * FROM finance_transactions WHERE id = ?", (tid,)) or {}

    def ingest_natural_text_or_sms(self, raw_text: str, account_id: Optional[str] = None) -> dict[str, Any]:
        """
        Parse Persian bank SMS OR natural Persian phrases like:
        - 'خرید میوه و سوپرمارکت ۸۵۰ هزار تومان'
        - 'واریز پروژه ۱۸.۵ میلیون تومان'
        - 'بانک سامان\nبرداشت: 4,500,000 ریال\nفروشگاه افق'
        """
        norm = raw_text.translate(PERSIAN_DIGITS_TRANS).strip()
        if not norm:
            raise ValueError("متن تراکنش خالی است.")

        low = norm.lower()
        tx_type = "income" if any(k in low for k in INCOME_KEYWORDS) and "برداشت" not in low else "expense"

        # Detect currency & multiplier (میلیارد / میلیون / هزار / ریال / دلار / تتر / تومان)
        currency = "IRT"
        amount_val: Optional[float] = None

        m_unit = re.search(r"(\d+(?:[.,/]\d+)?)\s*(میلیارد|میلیون|ملیون|هزار|تومان|تومن|ریال|دلار|تتر|usdt|usd)", low)
        if m_unit:
            num_str = m_unit.group(1).replace(",", "")
            if "/" in num_str:
                num_str = num_str.replace("/", ".")
            val = float(num_str)
            unit = m_unit.group(2)
            if unit == "میلیارد":
                amount_val = val * 1_000_000_000
            elif unit in ("میلیون", "ملیون"):
                amount_val = val * 1_000_000
            elif unit == "هزار":
                amount_val = val * 1_000
            elif unit == "ریال":
                # Check comma-grouped full rial amount like 4,500,000 ریال
                m_big = re.search(r"([\d,]{4,})\s*ریال", norm)
                raw_rial = float(m_big.group(1).replace(",", "")) if m_big else val
                amount_val = round(raw_rial / 10.0, 0)
                currency = "IRT"
            elif unit in ("دلار", "usd"):
                amount_val = val
                currency = "USD"
            elif unit in ("تتر", "usdt"):
                amount_val = val
                currency = "USDT"
            else:
                m_big = re.search(r"([\d,]{4,})\s*(?:تومان|تومن)", norm)
                amount_val = float(m_big.group(1).replace(",", "")) if m_big else val

        if amount_val is None:
            m_any = re.search(r"([\d,]{4,}|\d+(?:\.\d+)?)", norm)
            if not m_any:
                raise ValueError("مبلغ قابل‌تشخیصی در متن پیدا نشد (مثال: ۸۵۰ هزار تومان).")
            amount_val = float(m_any.group(1).replace(",", ""))
            if "ریال" in low:
                amount_val = round(amount_val / 10.0, 0)

        # Auto-classify category
        if tx_type == "income":
            category = "حقوق و پروژه"
        else:
            category = "سایر هزینه‌ها"
            for cat, kws in EXPENSE_CATEGORY_KEYWORDS.items():
                if any(kw in low for kw in kws):
                    category = cat
                    break

        parsed_dt = parse_persian_natural_date(norm)
        tx_date = parsed_dt.isoformat() if parsed_dt else datetime.now(timezone.utc).date().isoformat()
        clean_title = norm.splitlines()[0][:110]

        tx = self.add_transaction(
            tx_type=tx_type,
            category=category,
            amount=amount_val,
            currency=currency,
            account_id=account_id,
            title=clean_title,
            source="smart_nlp_sms",
            tx_date=tx_date,
        )
        return tx

    # ---------------- Budgets, Bills/Debts, Investments & Goals ----------------

    def set_budget(self, category: str, monthly_limit_irt: float, alert_pct: int = 80) -> dict[str, Any]:
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO finance_budgets (category, monthly_limit_irt, alert_pct, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(category) DO UPDATE SET
              monthly_limit_irt=excluded.monthly_limit_irt,
              alert_pct=excluded.alert_pct,
              updated_at=excluded.updated_at
            """,
            (category.strip(), float(monthly_limit_irt), int(alert_pct), now),
        )
        return self.db.query_one("SELECT * FROM finance_budgets WHERE category = ?", (category.strip(),)) or {}

    def add_bill_or_debt(
        self,
        *,
        kind: str,
        title: str,
        counterparty: str = "",
        amount_irt: float,
        due_date: str,
        recurrence: str = "monthly",
    ) -> dict[str, Any]:
        bid = f"BIL-{uuid.uuid4().hex[:8]}"
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO finance_bills_debts
            (id, kind, title, counterparty, amount_irt, due_date, recurrence, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)
            """,
            (bid, kind, title.strip(), counterparty.strip(), float(amount_irt), due_date, recurrence, now, now),
        )
        return self.db.query_one("SELECT * FROM finance_bills_debts WHERE id = ?", (bid,)) or {}

    def settle_bill_or_debt(self, bill_id: str) -> dict[str, Any]:
        bill = self.db.query_one("SELECT * FROM finance_bills_debts WHERE id = ?", (bill_id,))
        if not bill:
            raise KeyError(f"Bill/Debt not found: {bill_id}")
        now = utc_now_iso()
        self.db.execute(
            "UPDATE finance_bills_debts SET status = 'paid', updated_at = ? WHERE id = ?",
            (now, bill_id),
        )
        tx_type = "income" if bill["kind"] == "receivable" else "expense"
        cat = "دریافت طلب" if tx_type == "income" else ("اقساط و بدهی" if bill["kind"] in ("installment", "debt") else "مسکن و قبوض")
        tx = self.add_transaction(
            tx_type=tx_type,
            category=cat,
            amount=float(bill["amount_irt"]),
            currency="IRT",
            title=f"تسویه: {bill['title']}",
            merchant_or_party=bill["counterparty"],
            source="bill_settlement",
        )
        return {"ok": True, "bill_id": bill_id, "transaction": tx}

    def sync_bill_to_task_radar(self, bill_id: str) -> dict[str, Any]:
        bill = self.db.query_one("SELECT * FROM finance_bills_debts WHERE id = ?", (bill_id,))
        if not bill:
            raise KeyError(f"Bill not found: {bill_id}")
        due_iso = f"{bill['due_date']}T10:00:00Z"
        task = self.tasks.create_task(
            f"💰 سررسید مالی: {bill['title']} ({int(bill['amount_irt']):,} تومان)",
            description=f"طرف حساب: {bill['counterparty'] or '—'} | سررسید: {bill['due_date']}",
            priority="high",
            status="next",
            due_at=due_iso,
            local_only=True,
            source="finance_cfo",
            tags=["مالی", bill["kind"]],
        )
        self.db.execute(
            "UPDATE finance_bills_debts SET linked_task_id = ?, updated_at = ? WHERE id = ?",
            (task["id"], utc_now_iso(), bill_id),
        )
        return task

    def upsert_investment(
        self,
        symbol: str,
        name: str,
        asset_class: str,
        quantity: float,
        avg_buy_price_irt: float,
        current_price_irt: float,
    ) -> dict[str, Any]:
        iid = f"INV-{uuid.uuid4().hex[:8]}"
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO finance_investments
            (id, symbol, name, asset_class, quantity, avg_buy_price_irt, current_price_irt, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (iid, symbol.upper().strip(), name.strip(), asset_class, float(quantity), float(avg_buy_price_irt), float(current_price_irt), now),
        )
        return self.db.query_one("SELECT * FROM finance_investments WHERE id = ?", (iid,)) or {}

    def create_goal(
        self,
        title: str,
        target_amount_irt: float,
        *,
        current_amount_irt: float = 0.0,
        target_date: Optional[str] = None,
    ) -> dict[str, Any]:
        gid = f"GOL-{uuid.uuid4().hex[:8]}"
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO finance_goals (id, title, target_amount_irt, current_amount_irt, target_date, priority, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 'high', ?, ?)
            """,
            (gid, title.strip(), float(target_amount_irt), float(current_amount_irt), target_date, now, now),
        )
        return self.db.query_one("SELECT * FROM finance_goals WHERE id = ?", (gid,)) or {}

    def contribute_to_goal(self, goal_id: str, add_amount_irt: float) -> dict[str, Any]:
        g = self.db.query_one("SELECT * FROM finance_goals WHERE id = ?", (goal_id,))
        if not g:
            raise KeyError(f"Goal not found: {goal_id}")
        new_amt = float(g["current_amount_irt"]) + float(add_amount_irt)
        self.db.execute(
            "UPDATE finance_goals SET current_amount_irt = ?, updated_at = ? WHERE id = ?",
            (new_amt, utc_now_iso(), goal_id),
        )
        return self.db.query_one("SELECT * FROM finance_goals WHERE id = ?", (goal_id,)) or {}

    def export_transactions_csv(self) -> str:
        txs = self.db.query_all("SELECT * FROM finance_transactions ORDER BY tx_date DESC, created_at DESC")
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["id", "tx_date", "tx_type", "category", "amount", "currency", "amount_irt", "title", "source"])
        for t in txs:
            writer.writerow(
                [
                    t["id"],
                    t["tx_date"],
                    t["tx_type"],
                    t["category"],
                    t["amount"],
                    t["currency"],
                    self.to_irt(t["amount"], t["currency"]),
                    t["title"],
                    t["source"],
                ]
            )
        return buf.getvalue()

    def get_base_snapshot(self) -> dict[str, Any]:
        rates = self._ensure_fx_rates()
        today = datetime.now(timezone.utc).date()
        month_start_iso = (today - timedelta(days=30)).isoformat()

        accounts = self.db.query_all("SELECT * FROM finance_accounts ORDER BY created_at ASC")
        enriched_accounts = []
        liquid_assets_irt = 0.0
        account_liabilities_irt = 0.0
        for a in accounts:
            val_irt = self.to_irt(a["balance"], a["currency"])
            if a["is_asset"]:
                liquid_assets_irt += val_irt
            else:
                account_liabilities_irt += abs(val_irt)
            enriched_accounts.append({**a, "balance_irt": val_irt})

        investments = self.db.query_all("SELECT * FROM finance_investments ORDER BY updated_at DESC")
        enriched_investments = []
        investments_market_irt = 0.0
        investments_cost_irt = 0.0
        for inv in investments:
            cost = round(float(inv["quantity"]) * float(inv["avg_buy_price_irt"]), 0)
            mkt = round(float(inv["quantity"]) * float(inv["current_price_irt"]), 0)
            pnl = mkt - cost
            pnl_pct = round((pnl / cost) * 100.0, 1) if cost > 0 else 0.0
            investments_cost_irt += cost
            investments_market_irt += mkt
            enriched_investments.append(
                {**inv, "cost_basis_irt": cost, "market_value_irt": mkt, "pnl_irt": pnl, "pnl_pct": pnl_pct}
            )

        bills = self.db.query_all("SELECT * FROM finance_bills_debts ORDER BY status DESC, due_date ASC")
        pending_payables_irt = sum(
            float(b["amount_irt"])
            for b in bills
            if b["status"] == "pending" and b["kind"] in ("bill", "installment", "debt", "subscription")
        )
        pending_receivables_irt = sum(
            float(b["amount_irt"]) for b in bills if b["status"] == "pending" and b["kind"] == "receivable"
        )

        txs = self.db.query_all("SELECT * FROM finance_transactions ORDER BY tx_date DESC, created_at DESC LIMIT 80")
        enriched_txs = []
        month_income_irt = 0.0
        month_expense_irt = 0.0
        spend_by_category: dict[str, float] = {}
        for tx in txs:
            amt_irt = self.to_irt(tx["amount"], tx["currency"])
            j_str = describe_date(datetime.fromisoformat(tx["tx_date"]).date()).jalali_persian_digits
            enriched_txs.append({**tx, "amount_irt": amt_irt, "jalali_date": j_str})
            if tx["tx_date"] >= month_start_iso:
                if tx["tx_type"] == "income":
                    month_income_irt += amt_irt
                elif tx["tx_type"] == "expense":
                    month_expense_irt += amt_irt
                    spend_by_category[tx["category"]] = spend_by_category.get(tx["category"], 0.0) + amt_irt

        budgets = self.db.query_all("SELECT * FROM finance_budgets ORDER BY monthly_limit_irt DESC")
        budget_status = []
        for b in budgets:
            spent = spend_by_category.get(b["category"], 0.0)
            lim = max(1.0, float(b["monthly_limit_irt"]))
            pct = round((spent / lim) * 100.0, 1)
            budget_status.append(
                {
                    "category": b["category"],
                    "limit_irt": lim,
                    "spent_irt": spent,
                    "remaining_irt": max(0.0, lim - spent),
                    "usage_pct": pct,
                    "state": "over" if pct > 100 else ("warn" if pct >= b["alert_pct"] else "healthy"),
                }
            )

        goals = self.db.query_all("SELECT * FROM finance_goals ORDER BY created_at ASC")
        enriched_goals = [
            {
                **g,
                "progress_pct": min(100.0, round((float(g["current_amount_irt"]) / max(1.0, float(g["target_amount_irt"]))) * 100.0, 1)),
            }
            for g in goals
        ]

        total_assets_irt = liquid_assets_irt + investments_market_irt + pending_receivables_irt
        total_liabilities_irt = account_liabilities_irt + pending_payables_irt
        net_worth_irt = total_assets_irt - total_liabilities_irt
        savings_rate_pct = (
            round(((month_income_irt - month_expense_irt) / month_income_irt) * 100.0, 1)
            if month_income_irt > 0
            else 0.0
        )
        monthly_burn = max(15_000_000.0, month_expense_irt)
        runway_months = round(liquid_assets_irt / monthly_burn, 1)

        # Financial Health Score (0 - 100)
        fin_score = int(
            max(
                25,
                min(
                    100,
                    round(
                        min(35.0, max(0.0, savings_rate_pct))
                        + min(35.0, runway_months * 5.0)
                        + (20.0 if all(bs["state"] != "over" for bs in budget_status) else 8.0)
                        + 10.0
                    ),
                ),
            )
        )

        # Constructive Critical CFO Advisor Warnings
        cfo_alerts: list[dict[str, str]] = []
        for bs in budget_status:
            if bs["state"] == "over":
                cfo_alerts.append(
                    {
                        "severity": "critical",
                        "title": f"عبور از سقف بودجه در دستهٔ «{bs['category']}»",
                        "advice": f"هزینهٔ ۳۰ روز اخیر ({int(bs['spent_irt']):,} تومان) به {bs['usage_pct']}٪ سقف ماهانه رسیده است.",
                    }
                )
            elif bs["state"] == "warn":
                cfo_alerts.append(
                    {
                        "severity": "warning",
                        "title": f"نزدیک شدن به سقف بودجهٔ «{bs['category']}»",
                        "advice": f"{bs['usage_pct']}٪ بودجه مصرف شده؛ تنها {int(bs['remaining_irt']):,} تومان تا پایان ماه باقی مانده است.",
                    }
                )

        for b in bills:
            if b["status"] == "pending":
                days_until = (datetime.fromisoformat(b["due_date"]).date() - today).days
                if days_until <= 5 and b["kind"] != "receivable":
                    cfo_alerts.append(
                        {
                            "severity": "warning",
                            "title": f"سررسید نزدیک: {b['title']} ({days_until} روز دیگر)",
                            "advice": f"مبلغ {int(b['amount_irt']):,} تومان تا تاریخ {b['due_date']} سررسید می‌شود.",
                        }
                    )

        if savings_rate_pct >= 25:
            cfo_alerts.append(
                {
                    "severity": "positive",
                    "title": f"نرخ پس‌انداز عالی ({savings_rate_pct}٪)",
                    "advice": "مازاد نقدینگی ماه جاری برای انتقال به صندوق درآمد ثابت یا اهداف پس‌انداز آماده است.",
                }
            )

        return {
            "fx_rates": rates,
            "summary": {
                "liquid_assets_irt": liquid_assets_irt,
                "investments_market_irt": investments_market_irt,
                "investments_pnl_irt": investments_market_irt - investments_cost_irt,
                "pending_receivables_irt": pending_receivables_irt,
                "total_assets_irt": total_assets_irt,
                "total_liabilities_irt": total_liabilities_irt,
                "net_worth_irt": net_worth_irt,
                "month_income_irt": month_income_irt,
                "month_expense_irt": month_expense_irt,
                "month_net_cashflow_irt": month_income_irt - month_expense_irt,
                "savings_rate_pct": savings_rate_pct,
                "runway_months": runway_months,
                "financial_health_score": fin_score,
            },
            "accounts": enriched_accounts,
            "transactions": enriched_txs,
            "budgets": budget_status,
            "bills_and_debts": bills,
            "investments": enriched_investments,
            "goals": enriched_goals,
            "cfo_alerts": cfo_alerts,
        }

    def get_dashboard(self) -> dict[str, Any]:
        base = self.get_base_snapshot()
        base["intelligence"] = self.intelligence.get_full_intelligence_payload()
        return base

    # ---------------- Multi-Currency Account Transfer & Wealth/Loan Calculators ----------------

    def transfer_between_accounts(
        self,
        from_account_id: str,
        to_account_id: str,
        amount: float,
        note: str = "",
    ) -> dict[str, Any]:
        if from_account_id == to_account_id:
            raise ValueError("حساب مبدأ و مقصد نمی‌توانند یکسان باشند.")
        if amount <= 0:
            raise ValueError("مبلغ انتقال باید بزرگ‌تر از صفر باشد.")

        src = self.db.query_one("SELECT * FROM finance_accounts WHERE id = ?", (from_account_id,))
        dst = self.db.query_one("SELECT * FROM finance_accounts WHERE id = ?", (to_account_id,))
        if not src or not dst:
            raise KeyError("حساب مبدأ یا مقصد یافت نشد.")

        rates = self._ensure_fx_rates()
        amount_in_irt = float(amount) * float(rates.get(src["currency"].upper(), 1.0))
        dst_rate = float(rates.get(dst["currency"].upper(), 1.0))
        credited_in_dst = round(amount_in_irt / max(0.0001, dst_rate), 4)
        now = utc_now_iso()

        self.db.execute(
            "UPDATE finance_accounts SET balance = balance - ?, updated_at = ? WHERE id = ?",
            (float(amount), now, from_account_id),
        )
        self.db.execute(
            "UPDATE finance_accounts SET balance = balance + ?, updated_at = ? WHERE id = ?",
            (credited_in_dst, now, to_account_id),
        )
        tx = self.add_transaction(
            tx_type="transfer",
            category="انتقال بین حساب‌ها",
            amount=float(amount),
            currency=src["currency"],
            account_id=from_account_id,
            title=note.strip() or f"انتقال از {src['name']} به {dst['name']}",
            merchant_or_party=dst["name"],
            adjust_account=False,
        )
        return {
            "ok": True,
            "debited": float(amount),
            "debited_currency": src["currency"],
            "credited": credited_in_dst,
            "credited_currency": dst["currency"],
            "transaction": tx,
        }

    def simulate_wealth_and_loan(
        self,
        *,
        monthly_saving_irt: float = 20_000_000,
        annual_return_pct: float = 28.0,
        years: int = 5,
        loan_principal_irt: float = 200_000_000,
        loan_annual_rate_pct: float = 23.0,
        loan_months: int = 36,
    ) -> dict[str, Any]:
        # Compound wealth projection
        dash = self.get_dashboard()["summary"]
        balance = max(0.0, float(dash["net_worth_irt"]))
        r_month = (float(annual_return_pct) / 100.0) / 12.0
        yearly_curve: list[dict[str, Any]] = []
        total_months = max(1, min(360, int(years) * 12))
        for m in range(1, total_months + 1):
            balance = balance * (1.0 + r_month) + float(monthly_saving_irt)
            if m % 12 == 0:
                yearly_curve.append({"year": m // 12, "projected_net_worth_irt": round(balance)})

        # Amortization monthly installment
        n = max(1, int(loan_months))
        lr = (float(loan_annual_rate_pct) / 100.0) / 12.0
        if lr > 0:
            monthly_installment = float(loan_principal_irt) * (lr * ((1 + lr) ** n)) / (((1 + lr) ** n) - 1)
        else:
            monthly_installment = float(loan_principal_irt) / n
        total_repayment = monthly_installment * n

        # 25x annual expenses FIRE number
        monthly_exp = max(10_000_000.0, float(dash["month_expense_irt"] or 25_000_000.0))
        fire_target_irt = round(monthly_exp * 12.0 * 25.0)

        return {
            "starting_net_worth_irt": round(dash["net_worth_irt"]),
            "projected_final_irt": round(balance),
            "fire_target_irt": fire_target_irt,
            "yearly_curve": yearly_curve,
            "loan": {
                "principal_irt": round(loan_principal_irt),
                "monthly_installment_irt": round(monthly_installment),
                "total_repayment_irt": round(total_repayment),
                "total_interest_irt": round(total_repayment - float(loan_principal_irt)),
            },
        }
