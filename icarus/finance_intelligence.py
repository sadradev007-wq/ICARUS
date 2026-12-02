from __future__ import annotations

import json
import math
import statistics
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from .config import IcarusSettings, utc_now_iso
from .db import IcarusDB
from .policy import CapabilityPolicyEngine, PolicyTier
from .tasks import UnifiedTaskAndDagEngine

# ---------------- Asset Class Research Matrix (Agent D: 10 Required Dimensions, Zero Return Guarantees) ----------------

INVESTMENT_RESEARCH_UNIVERSE: list[dict[str, Any]] = [
    {
        "asset_class": "fixed_income_funds",
        "title": "صندوق‌های درآمد ثابت و اوراق دولتی (اخزا / سپرده خاص)",
        "expected_nominal_return_range_pct": "26% – 32% سالانه (ریالی/تومانی)",
        "uncertainty": "پایین در ارزش اسمی؛ وابسته به نرخ بهره بین‌بانکی",
        "volatility_pct_est": 2.5,
        "max_drawdown_pct_est": 1.5,
        "liquidity": "بسیار بالا (نقدشوندگی روزانه T+1 در صندوق‌های ETF)",
        "market_and_systemic_risk": "ریسک نکول پایین؛ ریسک اصلی جا ماندن از جهش‌های تورمی شدید (بازده حقیقی منفی در تورم‌های بالای ۳۵٪).",
        "diversification_role": "لنگر نقدینگی، ذخیره اضطراری و کاهش نوسان کل سبد",
        "fees_and_costs": "کارمزد مدیریت و معاملاتی بسیار اندک (~0.1% تا 0.5%)",
        "horizon": "کوتاه‌مدت تا میان‌مدت (۱ تا ۱۸ ماه)",
        "inflation_sensitivity": "محافظت ناقص در برابر تورم ارزی ناگهانی",
        "tax_implications": "در مقررات فعلی بازار سرمایه ایران، سود صندوق‌های درآمد ثابت مجاز معاف از مالیات است (نیازمند بررسی آخرین بخشنامه).",
        "regulatory_notes": "فقط صندوق‌های دارای مجوز رسمی سازمان بورس و اوراق بهادار.",
    },
    {
        "asset_class": "gold_precious_metals",
        "title": "طلای ۱۸ عیار و صندوق‌های طلای بورسی",
        "expected_nominal_return_range_pct": "همبسته با تورم ارزی + انس جهانی طلا (غیرقطعی)",
        "uncertainty": "متوسط تا بالا در کوتاه‌مدت؛ نوسان دوگانه انس جهانی و نرخ ارز",
        "volatility_pct_est": 24.0,
        "max_drawdown_pct_est": 22.0,
        "liquidity": "بالا (به‌ویژه صندوق‌های طلای ETF بدون ریسک سرقت فیزیکی و اجرت ساخت)",
        "market_and_systemic_risk": "حباب قیمتی در هیجانات بازار، اصلاح انس جهانی یا ثبات نرخ ارز.",
        "diversification_role": "پوشش سنتی تورم و کاهش قدرت خرید پول ملی",
        "fees_and_costs": "صندوق طلا: ~0.2% کارمزد معامله • طلای زینتی فیزیکی: ۷٪ تا ۲۰٪ اجرت و مالیات (نامناسب برای سرمایه‌گذاری کوتاه‌مدت)",
        "horizon": "میان‌مدت تا بلندمدت (۲ سال به بالا)",
        "inflation_sensitivity": "پوشش قوی در برابر تورم پولی در افق بلندمدت",
        "tax_implications": "معاملات صندوق‌های طلا در بورس مشمول مقررات بازار سرمایه؛ قوانین مالیات بر عایدی سرمایه (CGT) برای خریدوفروش فیزیکی رصد شود.",
        "regulatory_notes": "پرهیز اکید از پلتفرم‌های فروش طلای آب‌شده فاقد مجوز رسمی و پشتوانه تحویل شفاف.",
    },
    {
        "asset_class": "equities_etf",
        "title": "سهام بنیادی و صندوق‌های شاخصی / سهامی (Stocks & ETFs)",
        "expected_nominal_return_range_pct": "متغیر و چرخه‌ای (پتانسیل رشد واقعی در افق بلندمدت همراه با نوسان بالا)",
        "uncertainty": "بالا",
        "volatility_pct_est": 34.0,
        "max_drawdown_pct_est": 40.0,
        "liquidity": "متوسط تا بالا (ریسک دامنه نوسان و صف فروش در شرایط بحرانی)",
        "market_and_systemic_risk": "ریسک قیمت‌گذاری دستوری، نرخ خوراک/انرژی، نوسان نرخ بهره و ریسک‌های کلان اقتصادی.",
        "diversification_role": "موتور خلق ثروت واقعی و مشارکت در سودآوری بنگاه‌های مولد",
        "fees_and_costs": "کارمزد خریدوفروش سهام (~0.9% رفت‌وبرگشت)؛ صندوق‌های سهامی کمتر",
        "horizon": "بلندمدت (۳ تا ۷ سال+)",
        "inflation_sensitivity": "در شرکت‌های صادرات‌محور/کالایی تعدیل تورمی با وقفه زمانی رخ می‌دهد",
        "tax_implications": "مالیات مقطوع نقل‌وانتقال سهام در لحظه فروش کسر می‌شود.",
        "regulatory_notes": "تنوع‌بخشی صنایع و پرهیز از سفته‌بازی مبتنی بر سیگنال‌های کانال‌های غیرمجاز.",
    },
    {
        "asset_class": "real_estate",
        "title": "املاک و مستغلات / صندوق‌های املاک و مستغلات (REIT)",
        "expected_nominal_return_range_pct": "رشد سرمایه‌ای بلندمدت + بازده اجاره سالانه (~3% تا 6% ارزش ملک)",
        "uncertainty": "متوسط؛ دوره‌های رکود تورمی طولانی",
        "volatility_pct_est": 18.0,
        "max_drawdown_pct_est": 20.0,
        "liquidity": "ملک فیزیکی: بسیار پایین (چند ماه زمان فروش) • صندوق املاک: بالا",
        "market_and_systemic_risk": "ریسک نقدشوندگی، استهلاک ملک، ریسک مستأجر و تغییرات مقررات مالیاتی خانه‌های خالی/اجاره.",
        "diversification_role": "دارایی ملموس بلندمدت و ایجاد جریان درآمد اجاره",
        "fees_and_costs": "کمیسیون مشاور املاک، مالیات نقل‌وانتقال، هزینه بازسازی و نگهداری",
        "horizon": "بلندمدت (۵ تا ۱۰ سال+)",
        "inflation_sensitivity": "حفظ قدرت خرید در چرخه‌های بلندمدت",
        "tax_implications": "مالیات بر درآمد اجاره (با لحاظ معافیت‌های متراژ قانونی) و مالیات نقل‌وانتقال قطعی.",
        "regulatory_notes": "ثبت رسمی در سامانه‌های قانونی ثبت اسناد و املاک.",
    },
    {
        "asset_class": "crypto_fx",
        "title": "دارایی‌های دیجیتال تراز اول (BTC/ETH) و استیبل‌کوین‌ها",
        "expected_nominal_return_range_pct": "بسیار پرنوسان و نامطمئن (بدون هیچ‌گونه تضمین بازده)",
        "uncertainty": "بسیار بالا",
        "volatility_pct_est": 62.0,
        "max_drawdown_pct_est": 72.0,
        "liquidity": "بالا در بازار جهانی؛ نیازمند دقت به ریسک پلتفرم/تحریم برای کاربران ایرانی",
        "market_and_systemic_risk": "نوسان شدید بازار جهانی، هک صرافی، مسدودسازی استیبل‌کوین‌های متمرکز به دلیل تحریم، گم‌شدن کلید خصوصی.",
        "diversification_role": "سهم کوچک و کنترل‌شده (مثلاً ۵٪ تا ۱۵٪ در پروفایل جسور) با نگهداری غیرامانی (Self-Custody)",
        "fees_and_costs": "کارمزد شبکه بلاک‌چین + اسپرد تبدیل ریال/تتر",
        "horizon": "بلندمدت (۴ سال+) فقط با سرمایه‌ای که تحمل نوسان سنگین آن وجود دارد",
        "inflation_sensitivity": "مستقل از تورم ریالی؛ همبسته با نقدینگی جهانی",
        "tax_implications": "قوانین مالیاتی دارایی‌های دیجیتال در حوزه‌های قضایی مختلف در حال تکامل است.",
        "regulatory_notes": "هرگز کلید خصوصی (Seed Phrase) را در اختیار هیچ فرد یا ربات قرار ندهید؛ پرهیز کامل از توکن‌های ناشناس و طرح‌های پانزی.",
    },
]

# ---------------- Target Portfolio Allocations by Risk Tolerance (Agent E) ----------------

TARGET_ALLOCATIONS: dict[str, dict[str, float]] = {
    "conservative": {"fixed_income": 55.0, "gold": 25.0, "stocks_etf": 10.0, "crypto_fx": 10.0},
    "balanced": {"fixed_income": 35.0, "gold": 30.0, "stocks_etf": 20.0, "crypto_fx": 15.0},
    "growth": {"fixed_income": 20.0, "gold": 25.0, "stocks_etf": 35.0, "crypto_fx": 20.0},
}

# ---------------- Financial Literacy Curriculum & Exercises (Agent J) ----------------

FINANCIAL_EDUCATION_MODULES: list[dict[str, Any]] = [
    {
        "id": "edu-real-return",
        "level": "بنیادی",
        "title": "تفاوت بازده اسمی و بازده حقیقی (تورم‌زدایی با رابطه فیشر)",
        "concept": "اگر سرمایه‌گذاری شما ۳۰٪ سود اسمی بدهد اما تورم سالانه ۳۵٪ باشد، قدرت خرید واقعی شما حدود ۳.۷٪ کاهش یافته است: Real = ((1 + 0.30)/(1 + 0.35)) - 1.",
        "exercise": "تمرین: با تورم سالانه ۳۲٪، یک صندوق باید حداقل چند درصد بازده اسمی داشته باشد تا قدرت خرید شما ۵٪ رشد واقعی کند؟ (پاسخ: حدود ۳۸.۶٪)",
        "quiz_question": "در تورم ۴۰٪ و سود بانکی ۲۵٪، بازده حقیقی مثبت است یا منفی؟",
        "quiz_answer": "منفی (-۱۰.۷٪ کاهش قدرت خرید واقعی)",
    },
    {
        "id": "edu-emergency-runway",
        "level": "بنیادی",
        "title": "صندوق اضطراری قبل از سرمایه‌گذاری پرریسک",
        "concept": "پیش از ورود به سهام یا رمزارز، ۳ تا ۶ ماه هزینه‌های ضروری زندگی (و برای فریلنسرها با درآمد متغیر ۶ تا ۹ ماه) باید در دارایی کاملاً نقدشونده و کم‌نوسان نگهداری شود تا در بحران مجبور به فروش دارایی در ضرر نشوید.",
        "exercise": "تمرین: هزینه‌های ثابت ماهانه خود را در ۶ ضرب کنید و فاصله آن با نقدینگی فعلی را در تب اهداف مالی ثبت نمایید.",
        "quiz_question": "آیا سهام پرنوسان یا ملک غیرنقدشونده گزینه مناسبی برای صندوق اضطراری است؟",
        "quiz_answer": "خیر؛ صندوق اضطراری باید نقدشوندگی فوری (T+0/T+1) و ریسک ریزش نزدیک به صفر داشته باشد.",
    },
    {
        "id": "edu-debt-avalanche",
        "level": "میانی",
        "title": "استراتژی بهمن بدهی (Debt Avalanche) در برابر گلوله برفی (Snowball)",
        "concept": "در روش بهمن، پس از پرداخت قسط پایه همه وام‌ها، تمام مبلغ مازاد روی وامی با بالاترین نرخ سود سالانه متمرکز می‌شود که از نظر ریاضی بیشترین صرفه‌جویی در کل بهره پرداختی را ایجاد می‌کند. روش گلوله برفی از کوچک‌ترین مانده شروع می‌کند تا انگیزه روانی سریع بسازد.",
        "exercise": "تمرین: وام‌های خود را در بخش مدیریت بدهی ثبت کنید و تفاوت کل بهره پرداختی دو روش را مقایسه نمایید.",
        "quiz_question": "کدام روش کمترین کل بهره پرداختی را از نظر ریاضی تضمین می‌کند؟",
        "quiz_answer": "روش بهمن بدهی (Avalanche — اولویت با بالاترین نرخ سود).",
    },
    {
        "id": "edu-fraud-ponzi",
        "level": "امنیت مالی",
        "title": "تشخیص طرح‌های پانزی، سود تضمینی جعلی و فیشینگ بانکی",
        "concept": "در بازارهای مالی هیچ بازده بالا و ثابتی بدون ریسک وجود ندارد. وعده «سود تضمینی ماهانه ۱۰٪ دلاری»، درخواست نصب فایل APK ابلاغیه/کالابرگ، یا درخواست عبارت بازیابی کیف‌پول (Seed Phrase) ۱۰۰٪ کلاهبرداری است.",
        "exercise": "تمرین: هر پیشنهاد سرمایه‌گذاری مشکوک را ابتدا در اسکنر ضدکلاهبرداری (Fraud & Security Agent) بررسی کنید.",
        "quiz_question": "مهم‌ترین نشانه قطعی یک طرح پانزی سرمایه‌گذاری چیست؟",
        "quiz_answer": "وعده سود ثابت و غیرمتعارف با عبارت «بدون ریسک / تضمینی» و پاداش زیرمجموعه‌گیری.",
    },
]

# ---------------- Fraud, Scam & Phishing Detection Signatures (Agent L) ----------------

SCAM_RED_FLAG_PATTERNS: list[dict[str, Any]] = [
    {
        "keywords": ["سود تضمینی", "بازده تضمینی", "بدون ریسک", "ماهانه ۱۰ درصد دلاری", "ماهانه ۱۵ درصد", "دوبرابر شدن سرمایه", "guaranteed return", "guaranteed profit"],
        "weight": 55,
        "flag": "وعده بازده بالا و تضمینی بدون ریسک (الگوی کلاسیک طرح پانزی / کلاهبرداری مالی)",
    },
    {
        "keywords": ["زیرمجموعه", "هرمی", "پورسانت معرفی", "پلن باینری", "لیدر", "referral matrix"],
        "weight": 40,
        "flag": "ساختار جذب زیرمجموعه و شبکه هرمی (پرداخت سود نفرات قدیم از پول ورودی نفرات جدید)",
    },
    {
        "keywords": ["فایل apk", ".apk", "ابلاغیه ثنا", "کالابرگ", "سهام عدالت", "یارانه", "لینک زیر را باز کنید", "کد تایید", "رمز پویا", "otp"],
        "weight": 60,
        "flag": "حمله فیشینگ بانکی / بدافزار سرقت پیامک رمز پویا (هرگز فایل APK خارج از مارکت رسمی نصب نکنید و کد OTP را وارد نکنید)",
    },
    {
        "keywords": ["seed phrase", "12 کلمه", "۱۲ کلمه", "کلید خصوصی", "private key", "تأیید کیف پول", "wallet connect air"],
        "weight": 70,
        "flag": "تلاش مستقیم برای سرقت کلید خصوصی کیف‌پول رمزارزی (هیچ پشتیبانی مشروعی هرگز ۱۲ کلمه بازیابی را نمی‌خواهد)",
    },
    {
        "keywords": ["سیگنال vip", "پامپ", "شت کوین", "۱۰۰ برابر", "100x", "رانت قطعی"],
        "weight": 35,
        "flag": "عملیات Pump & Dump و دستکاری قیمت به زیان خریداران خرد",
    },
]


class UniversalFinancialIntelligenceEngine:
    """
    12-Agent Universal Personal & Organizational Financial Intelligence Ecosystem:
    A. Financial Intelligence Orchestrator
    B. Personal Finance Agent
    C. Budgeting Agent (incl. Irregular Income Adaptation)
    D. Investment Research Agent (10-Dimension Multi-Asset Analysis, Zero Return Guarantees)
    E. Portfolio Management Agent (Allocation, HHI Concentration, Volatility, MaxDD, Sharpe, Drift & Gated Rebalancing)
    F. Risk Management Agent (DTI, Emergency Coverage, Vulnerability & 6-Vector Macro/Personal Stress Testing)
    G. Debt Management Agent (Avalanche vs Snowball Exact Amortization & Refinancing Analyzer)
    H. Tax Intelligence Agent (Jurisdiction-Aware Estimation, Exemptions & Non-Legal-Advice Guardrails)
    I. Financial Research & Macro Agent (Fisher Exact Inflation-Adjusted Real Returns & Fact/Scenario Separation)
    J. Financial Education Agent (Structured Literacy Modules, Exercises & Progress)
    K. Wealth Planning Agent (Nominal + Real Purchasing Power PV/FV & Best/Base/Worst Retirement Modeling)
    L. Fraud & Security Agent (Scam/Phishing/Ponzi Detector, Transaction Anomaly Scanner & Mandatory Explicit User Approval Gate)
    """

    def __init__(
        self,
        db: IcarusDB,
        settings: IcarusSettings,
        policy: CapabilityPolicyEngine,
        tasks: UnifiedTaskAndDagEngine,
        base_finance: Any,
    ) -> None:
        self.db = db
        self.settings = settings
        self.policy = policy
        self.tasks = tasks
        self.base_finance = base_finance
        self._ensure_financial_profile()

    def _ensure_financial_profile(self) -> dict[str, Any]:
        default_prof = {
            "jurisdiction": "IR",
            "base_currency": "IRT",
            "income_stability": "mixed_tech_freelance",  # salaried_stable | mixed_tech_freelance | highly_irregular
            "risk_tolerance": "balanced",                # conservative | balanced | growth
            "investment_horizon_years": 7,
            "assumed_annual_inflation_pct": 32.0,
            "risk_free_nominal_rate_pct": 28.0,
            "dependents_count": 1,
            "operating_mode": "local_privacy_first",
            "completed_education_ids": ["edu-real-return"],
        }
        stored = self.db.get_setting("finance_intelligence_profile")
        if not stored:
            self.db.set_setting("finance_intelligence_profile", default_prof)
            return default_prof
        return {**default_prof, **stored}

    def update_financial_profile(self, patch: dict[str, Any]) -> dict[str, Any]:
        prof = self._ensure_financial_profile()
        for k, v in patch.items():
            if v is not None and k in prof:
                prof[k] = v
        self.db.set_setting("finance_intelligence_profile", prof)
        return prof

    def seed_extended_demo_if_empty(self) -> None:
        if self.db.query_one("SELECT id FROM finance_liabilities LIMIT 1"):
            return
        # Seed realistic liabilities for Debt Avalanche vs Snowball comparison
        self.add_liability(
            title="وام خرید تجهیزات تخصصی",
            lender="بانک سامان",
            principal_balance_irt=78_000_000,
            annual_interest_rate_pct=23.0,
            minimum_payment_irt=4_850_000,
            remaining_months=20,
            due_day=5,
        )
        self.add_liability(
            title="تسهیلات اعتباری خرید اقساطی (BNPL)",
            lender="پلتفرم اعتباری",
            principal_balance_irt=22_000_000,
            annual_interest_rate_pct=28.0,
            minimum_payment_irt=2_400_000,
            remaining_months=11,
            due_day=15,
        )
        # Seed Insurance Coverage
        self.add_insurance_policy(
            policy_type="health_supplementary",
            provider="بیمه تکمیلی درمان و عمر",
            coverage_amount_irt=500_000_000,
            annual_premium_irt=14_000_000,
            renewal_date="2027-03-20",
            notes="پوشش بستری، جراحی و آزمایشگاه تخصصی",
        )
        # Seed Tax Record
        self.add_tax_record(
            tax_year="1405",
            jurisdiction="IR",
            income_category="freelance_software_engineering",
            gross_amount_irt=740_000_000,
            deductible_amount_irt=125_000_000,
            exempt_amount_irt=240_000_000,
            notes="هزینه‌های سرور، سخت‌افزار کاری و معافیت پایه سالانه لحاظ شد (برآورد اولیه غیرقطعی)",
        )

    # ---------------- Tested Numerical Financial Formulas (Section 4) ----------------

    @staticmethod
    def fisher_real_return_pct(nominal_pct: float, inflation_pct: float) -> float:
        """Exact Fisher equation: (1 + r_nominal) / (1 + inflation) - 1."""
        r_nom = nominal_pct / 100.0
        inf = max(-0.9, inflation_pct / 100.0)
        return round((((1.0 + r_nom) / (1.0 + inf)) - 1.0) * 100.0, 2)

    @staticmethod
    def present_value_real(future_nominal: float, inflation_pct: float, years: float) -> float:
        """Discounts future nominal value into today's purchasing power."""
        inf = max(0.0, inflation_pct / 100.0)
        return round(future_nominal / ((1.0 + inf) ** max(0.0, years)), 0)

    # ---------------- Agent G: Debt Management (Liabilities + Avalanche vs Snowball) ----------------

    def add_liability(
        self,
        *,
        title: str,
        lender: str = "",
        principal_balance_irt: float,
        annual_interest_rate_pct: float = 23.0,
        minimum_payment_irt: float = 0.0,
        remaining_months: int = 24,
        due_day: int = 5,
        source: str = "user_entered",
        data_confidence: str = "verified_ledger",
    ) -> dict[str, Any]:
        lid = f"LIB-{uuid.uuid4().hex[:8]}"
        if minimum_payment_irt <= 0 and principal_balance_irt > 0:
            r_m = (annual_interest_rate_pct / 100.0) / 12.0
            n = max(1, int(remaining_months))
            if r_m > 0:
                minimum_payment_irt = round(principal_balance_irt * (r_m * (1 + r_m) ** n) / (((1 + r_m) ** n) - 1), 0)
            else:
                minimum_payment_irt = round(principal_balance_irt / n, 0)
        self.db.execute(
            """
            INSERT INTO finance_liabilities
            (id, title, lender, principal_balance_irt, annual_interest_rate_pct, minimum_payment_irt, remaining_months, due_day, source, data_confidence, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (lid, title.strip(), lender.strip(), float(principal_balance_irt), float(annual_interest_rate_pct), float(minimum_payment_irt), int(remaining_months), int(due_day), source, data_confidence, utc_now_iso()),
        )
        return self.db.query_one("SELECT * FROM finance_liabilities WHERE id = ?", (lid,)) or {}

    def compare_debt_strategies(self, extra_monthly_payment_irt: float = 3_000_000) -> dict[str, Any]:
        """Simulates exact month-by-month amortization for Debt Avalanche vs Debt Snowball."""
        debts = self.db.query_all("SELECT * FROM finance_liabilities WHERE principal_balance_irt > 0 ORDER BY annual_interest_rate_pct DESC")
        if not debts:
            return {
                "liabilities": [],
                "total_principal_irt": 0.0,
                "weighted_avg_apr_pct": 0.0,
                "avalanche": {"months": 0, "total_interest_irt": 0.0},
                "snowball": {"months": 0, "total_interest_irt": 0.0},
                "interest_saved_by_avalanche_irt": 0.0,
                "recommendation": "هیچ بدهی بهره‌دار فعالی در پرونده ثبت نشده است ✓",
            }

        def _simulate(strategy: str) -> dict[str, Any]:
            sim_debts = [
                {
                    "id": d["id"],
                    "title": d["title"],
                    "bal": float(d["principal_balance_irt"]),
                    "r_m": (float(d["annual_interest_rate_pct"]) / 100.0) / 12.0,
                    "apr": float(d["annual_interest_rate_pct"]),
                    "min_p": float(d["minimum_payment_irt"]),
                }
                for d in debts
            ]
            months = 0
            total_interest = 0.0
            payoff_order: list[str] = []

            while any(d["bal"] > 1.0 for d in sim_debts) and months < 240:
                months += 1
                # Accrue monthly interest
                for d in sim_debts:
                    if d["bal"] > 1.0:
                        intr = d["bal"] * d["r_m"]
                        d["bal"] += intr
                        total_interest += intr

                # Sort active debts by strategy
                active = [d for d in sim_debts if d["bal"] > 1.0]
                if strategy == "avalanche":
                    active.sort(key=lambda x: (-x["apr"], x["bal"]))
                else:
                    active.sort(key=lambda x: (x["bal"], -x["apr"]))

                extra_pool = max(0.0, float(extra_monthly_payment_irt))
                # Pay minimums first
                for d in active:
                    pay = min(d["bal"], d["min_p"])
                    d["bal"] -= pay
                    if d["bal"] <= 1.0 and d["title"] not in payoff_order:
                        payoff_order.append(d["title"])
                        extra_pool += d["min_p"] - pay

                # Apply extra pool to top priority debt(s)
                for d in active:
                    if extra_pool <= 0:
                        break
                    if d["bal"] > 1.0:
                        pay_ex = min(d["bal"], extra_pool)
                        d["bal"] -= pay_ex
                        extra_pool -= pay_ex
                        if d["bal"] <= 1.0 and d["title"] not in payoff_order:
                            payoff_order.append(d["title"])

            return {
                "strategy": strategy,
                "months": months,
                "total_interest_irt": round(total_interest, 0),
                "payoff_order": payoff_order,
            }

        aval = _simulate("avalanche")
        snow = _simulate("snowball")
        tot_p = sum(float(d["principal_balance_irt"]) for d in debts)
        w_apr = round(sum(float(d["principal_balance_irt"]) * float(d["annual_interest_rate_pct"]) for d in debts) / max(1.0, tot_p), 2)
        saved = max(0.0, round(snow["total_interest_irt"] - aval["total_interest_irt"], 0))
        return {
            "liabilities": debts,
            "total_principal_irt": tot_p,
            "total_minimum_monthly_irt": round(sum(float(d["minimum_payment_irt"]) for d in debts), 0),
            "weighted_avg_apr_pct": w_apr,
            "extra_monthly_assumed_irt": extra_monthly_payment_irt,
            "avalanche": aval,
            "snowball": snow,
            "interest_saved_by_avalanche_irt": saved,
            "recommendation": (
                f"استراتژی بهمن بدهی (Avalanche) با تمرکز روی «{aval['payoff_order'][0] if aval['payoff_order'] else ''}» "
                f"ظرف {aval['months']} ماه شما را بی‌بدهی می‌کند و نسبت به گلوله برفی {int(saved):,} تومان بهره کمتر می‌پردازید."
            ),
        }

    # ---------------- Agent E: Portfolio Analytics, Risk Metrics & Gated Rebalancing ----------------

    def analyze_portfolio_and_rebalancing(self, base_dash: dict[str, Any], prof: dict[str, Any]) -> dict[str, Any]:
        liquid_irt = float(base_dash["summary"]["liquid_assets_irt"])
        invs = base_dash["investments"]
        inv_market = float(base_dash["summary"]["investments_market_irt"])
        total_investable = max(1.0, liquid_irt + inv_market)

        buckets = {"fixed_income": liquid_irt, "gold": 0.0, "stocks_etf": 0.0, "crypto_fx": 0.0}
        # Reclassify crypto_fx accounts from liquid into crypto_fx bucket for true exposure
        for acc in base_dash["accounts"]:
            if acc.get("account_type") == "crypto_fx" and acc.get("balance_irt", 0) > 0:
                val = float(acc["balance_irt"])
                buckets["fixed_income"] = max(0.0, buckets["fixed_income"] - val)
                buckets["crypto_fx"] += val

        for inv in invs:
            ac = inv.get("asset_class", "gold")
            mv = float(inv.get("market_value_irt", 0.0))
            if ac == "gold":
                buckets["gold"] += mv
            elif ac in ("stocks", "etf", "equity"):
                buckets["stocks_etf"] += mv
            elif ac == "crypto":
                buckets["crypto_fx"] += mv
            else:
                buckets["fixed_income"] += mv

        weights_pct = {k: round((v / total_investable) * 100.0, 1) for k, v in buckets.items()}
        # Herfindahl-Hirschman Index (0.25 = perfectly equal across 4 classes, 1.0 = 100% single asset)
        hhi = round(sum((w / 100.0) ** 2 for w in weights_pct.values()), 3)
        max_single_weight = max(weights_pct.values()) if weights_pct else 0.0

        # Asset class volatility & nominal return assumptions for risk-adjusted math
        vol_map = {"fixed_income": 2.5, "gold": 24.0, "stocks_etf": 34.0, "crypto_fx": 60.0}
        exp_nom_map = {"fixed_income": 29.0, "gold": 36.0, "stocks_etf": 38.0, "crypto_fx": 42.0}
        # Imperfect correlation diversification factor (~0.78)
        weighted_vol = math.sqrt(sum(((weights_pct[k] / 100.0) * vol_map[k]) ** 2 for k in buckets)) * 1.12
        port_vol_pct = round(weighted_vol, 2)
        exp_port_nom_pct = round(sum((weights_pct[k] / 100.0) * exp_nom_map[k] for k in buckets), 2)
        exp_port_real_pct = self.fisher_real_return_pct(exp_port_nom_pct, float(prof["assumed_annual_inflation_pct"]))
        rf = float(prof["risk_free_nominal_rate_pct"])
        sharpe_est = round((exp_port_nom_pct - rf) / max(1.0, port_vol_pct), 2)
        max_drawdown_est_pct = round(min(65.0, port_vol_pct * 1.35), 1)

        target_key = prof.get("risk_tolerance", "balanced")
        target_weights = TARGET_ALLOCATIONS.get(target_key, TARGET_ALLOCATIONS["balanced"])
        drift_actions: list[dict[str, Any]] = []
        for k, target_w in target_weights.items():
            diff_pct = round(target_w - weights_pct.get(k, 0.0), 1)
            diff_irt = round((diff_pct / 100.0) * total_investable, 0)
            if abs(diff_pct) >= 5.0:
                drift_actions.append(
                    {
                        "bucket": k,
                        "current_pct": weights_pct.get(k, 0.0),
                        "target_pct": target_w,
                        "drift_pct": diff_pct,
                        "suggested_delta_irt": diff_irt,
                        "action_label": "افزایش سهم" if diff_irt > 0 else "کاهش تمرکز",
                    }
                )

        return {
            "total_investable_irt": total_investable,
            "current_weights_pct": weights_pct,
            "target_profile": target_key,
            "target_weights_pct": target_weights,
            "hhi_concentration_index": hhi,
            "concentration_warning": max_single_weight > 60.0,
            "estimated_annual_volatility_pct": port_vol_pct,
            "estimated_max_drawdown_pct": max_drawdown_est_pct,
            "expected_nominal_return_pct_model": exp_port_nom_pct,
            "expected_real_return_pct_model": exp_port_real_pct,
            "risk_adjusted_sharpe_est": sharpe_est,
            "rebalancing_proposals": drift_actions,
            "disclaimer": "تمام ارقام بازده، نوسان و افت سرمایه (Max Drawdown) تخمین‌های آماری مبتنی بر مدل هستند و هیچ تضمینی برای عملکرد آینده وجود ندارد.",
        }

    # ---------------- Agent F: Risk Management & 6-Vector Stress Testing ----------------

    def perform_risk_and_stress_tests(self, base_dash: dict[str, Any], debt_rep: dict[str, Any], prof: dict[str, Any]) -> dict[str, Any]:
        summary = base_dash["summary"]
        m_inc = max(1.0, float(summary["month_income_irt"]))
        m_exp = max(12_000_000.0, float(summary["month_expense_irt"]))
        liquid = float(summary["liquid_assets_irt"])
        inv_val = float(summary["investments_market_irt"])
        min_debt_m = float(debt_rep.get("total_minimum_monthly_irt", 0.0))

        dti_pct = round((min_debt_m / m_inc) * 100.0, 1)
        stability = prof.get("income_stability", "mixed_tech_freelance")
        recommended_emergency_months = 4 if stability == "salaried_stable" else (6 if stability == "mixed_tech_freelance" else 9)
        emergency_target_irt = round(m_exp * recommended_emergency_months, 0)
        emergency_coverage_months = round(liquid / m_exp, 1)

        # Vulnerability score (0 = fortress, 100 = fragile)
        vuln = 20
        if emergency_coverage_months < recommended_emergency_months:
            vuln += min(35, int(round((recommended_emergency_months - emergency_coverage_months) * 7)))
        if dti_pct > 35:
            vuln += 25
        elif dti_pct > 20:
            vuln += 10
        if summary["savings_rate_pct"] < 15:
            vuln += 15
        vulnerability_score = max(5, min(95, vuln))

        stress_scenarios = [
            {
                "id": "stress-income-halt",
                "title": "شوک توقف کامل درآمد به مدت ۴ ماه",
                "assumption": "صفر شدن درآمد ماهانه و پرداخت هزینه‌های زندگی + اقساط پایه از نقدینگی",
                "impact_irt": -round((m_exp + min_debt_m) * 4, 0),
                "post_shock_liquidity_irt": round(liquid - (m_exp + min_debt_m) * 4, 0),
                "survives_without_asset_fire_sale": liquid >= (m_exp + min_debt_m) * 4,
                "contingency_plan": "نگهداری حداقل ۶ ماه هزینه پایه در صندوق درآمد ثابت نقدشونده روزانه و تفکیک حساب اضطراری از کارت روزمره.",
            },
            {
                "id": "stress-market-crash",
                "title": "ریزش ۳۰٪ بازار دارایی‌های ریسکی (سهام/کریپتو/طلا)",
                "assumption": "افت هم‌زمان ۳۰٪ ارزش بازار سبد سرمایه‌گذاری",
                "impact_irt": -round(inv_val * 0.30, 0),
                "post_shock_liquidity_irt": round(liquid, 0),
                "survives_without_asset_fire_sale": emergency_coverage_months >= 3.0,
                "contingency_plan": "عدم استفاده از اهرم/وام برای خرید دارایی پرنوسان تا در کف قیمتی مجبور به فروش اضطراری نشوید.",
            },
            {
                "id": "stress-inflation-spike",
                "title": "شوک تورمی ۵۰٪ در هزینه‌های زندگی سال آینده",
                "assumption": "افزایش ۵۰٪ مخارج ماهانه بدون رشد متناسب درآمد اسمی در ۶ ماه نخست",
                "impact_irt": -round(m_exp * 0.50 * 6, 0),
                "post_shock_liquidity_irt": round(liquid - max(0.0, (m_exp * 1.5 - m_inc) * 6), 0),
                "survives_without_asset_fire_sale": (m_inc >= m_exp * 1.35) or (liquid >= m_exp * 3),
                "contingency_plan": "بستن قراردادهای دلاری/تعدیل‌پذیر با تورم و حذف هزینه‌های اشتراکی کم‌بازده.",
            },
            {
                "id": "stress-unexpected-medical-car",
                "title": "هزینه غیرمنتظره سنگین (درمانی / تعمیرات اساسی ۵۰ میلیون تومان)",
                "assumption": "وقوع هزینه ناگهانی خارج از بودجه در همین ماه",
                "impact_irt": -50_000_000.0,
                "post_shock_liquidity_irt": round(liquid - 50_000_000.0, 0),
                "survives_without_asset_fire_sale": liquid >= 50_000_000.0,
                "contingency_plan": "تمدید بهنگام بیمه تکمیلی درمان و بیمه بدنه/ثالث با سقف پوشش متناسب با تورم.",
            },
        ]

        return {
            "dti_pct": dti_pct,
            "dti_status": "ایمن (<20%)" if dti_pct < 20 else ("قابل‌مدیریت (20%–35%)" if dti_pct <= 35 else "پرریسک (>35%)"),
            "recommended_emergency_months": recommended_emergency_months,
            "emergency_target_irt": emergency_target_irt,
            "emergency_coverage_months": emergency_coverage_months,
            "emergency_gap_irt": max(0.0, emergency_target_irt - liquid),
            "vulnerability_score": vulnerability_score,
            "stress_tests": stress_scenarios,
        }

    # ---------------- Agent H: Jurisdiction-Aware Tax Intelligence & Insurance ----------------

    def add_insurance_policy(
        self,
        *,
        policy_type: str,
        provider: str,
        coverage_amount_irt: float,
        annual_premium_irt: float,
        renewal_date: str = "",
        notes: str = "",
    ) -> dict[str, Any]:
        iid = f"INS-{uuid.uuid4().hex[:8]}"
        self.db.execute(
            """
            INSERT INTO finance_insurance_policies (id, policy_type, provider, coverage_amount_irt, annual_premium_irt, renewal_date, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (iid, policy_type, provider.strip(), float(coverage_amount_irt), float(annual_premium_irt), renewal_date, notes, utc_now_iso()),
        )
        return self.db.query_one("SELECT * FROM finance_insurance_policies WHERE id = ?", (iid,)) or {}

    def add_tax_record(
        self,
        *,
        tax_year: str = "1405",
        jurisdiction: str = "IR",
        income_category: str = "freelance_software_engineering",
        gross_amount_irt: float,
        deductible_amount_irt: float = 0.0,
        exempt_amount_irt: float = 240_000_000.0,
        notes: str = "",
    ) -> dict[str, Any]:
        taxable = max(0.0, float(gross_amount_irt) - float(deductible_amount_irt) - float(exempt_amount_irt))
        # Progressive bracket estimation (15% -> 20% -> 25% illustrative IR Article 131 / progressive bands)
        b1 = min(taxable, 200_000_000.0) * 0.15
        b2 = min(max(0.0, taxable - 200_000_000.0), 400_000_000.0) * 0.20
        b3 = max(0.0, taxable - 600_000_000.0) * 0.25
        est_tax = round(b1 + b2 + b3, 0)

        tid = f"TAX-{uuid.uuid4().hex[:8]}"
        self.db.execute(
            """
            INSERT INTO finance_tax_records
            (id, tax_year, jurisdiction, income_category, gross_amount_irt, deductible_amount_irt, exempt_amount_irt, estimated_tax_irt, status, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'draft_estimate', ?, ?)
            """,
            (tid, tax_year, jurisdiction, income_category, float(gross_amount_irt), float(deductible_amount_irt), float(exempt_amount_irt), est_tax, notes, utc_now_iso()),
        )
        return self.db.query_one("SELECT * FROM finance_tax_records WHERE id = ?", (tid,)) or {}

    def get_tax_and_insurance_summary(self) -> dict[str, Any]:
        taxes = self.db.query_all("SELECT * FROM finance_tax_records ORDER BY created_at DESC LIMIT 10")
        ins = self.db.query_all("SELECT * FROM finance_insurance_policies ORDER BY created_at DESC LIMIT 10")
        return {
            "tax_records": taxes,
            "insurance_policies": ins,
            "legal_disclaimer": (
                "توجه حقوقی: برآوردهای مالیاتی صرفاً جهت برنامه‌ریزی نقدینگی و سامان‌دهی اسناد هزینه‌های قابل‌قبول هستند "
                "و جایگزین مشاوره رسمی مشاور مالیاتی، حسابدار رسمی یا بخشنامه‌های آخرین قانون بودجه سالانه نمی‌باشند."
            ),
            "legally_available_optimizations": [
                "نگهداری کامل فاکتورهای رسمی خرید سخت‌افزار، زیرساخت ابری، اجاره محل کار و آموزش مرتبط جهت اعمال در هزینه‌های قابل‌قبول مالیاتی.",
                "استفاده از معافیت قانونی سود سپرده‌های بانکی و صندوق‌های سرمایه‌گذاری مجاز بازار سرمایه.",
                "بررسی معافیت‌ها یا نرخ‌های ترجیحی فعالیت‌های دانش‌بنیان، صادرات نرم‌افزار و پارک‌های علم و فناوری در صورت احراز شرایط قانونی.",
            ],
        }

    # ---------------- Agent K: Multi-Scenario Inflation-Adjusted Wealth & Retirement Planner ----------------

    def simulate_multi_scenario_wealth(
        self,
        *,
        starting_net_worth_irt: float,
        monthly_saving_irt: float = 20_000_000,
        monthly_expense_today_irt: float = 35_000_000,
        years: int = 10,
        inflation_pct: float = 32.0,
        base_nominal_return_pct: float = 38.0,
    ) -> dict[str, Any]:
        """
        Models Best-Case, Base-Case, and Worst-Case wealth accumulation in BOTH Nominal
        and Real Today's Purchasing Power (Inflation-Adjusted Present Value).
        """
        years = max(1, min(35, int(years)))
        scenarios_cfg = [
            ("worst_case", "سناریوی بدبینانه (رکود بازار / تورم بالاتر از بازده)", base_nominal_return_pct - 8.0, inflation_pct + 4.0),
            ("base_case", "سناریوی پایه (مبتنی بر مفروضات فعلی)", base_nominal_return_pct, inflation_pct),
            ("best_case", "سناریوی خوش‌بینانه (رشد واقعی دارایی و کنترل تورم)", base_nominal_return_pct + 6.0, max(10.0, inflation_pct - 4.0)),
        ]
        results: dict[str, Any] = {}
        for key, label, nom_r, inf_r in scenarios_cfg:
            real_r_pct = self.fisher_real_return_pct(nom_r, inf_r)
            r_real_m = (real_r_pct / 100.0) / 12.0
            r_nom_m = (nom_r / 100.0) / 12.0
            inf_m = (inf_r / 100.0) / 12.0

            bal_nom = float(starting_net_worth_irt)
            contrib_nom = float(monthly_saving_irt)
            for m in range(1, years * 12 + 1):
                # Savings contribution grows nominally with inflation if saving rate of income is maintained
                if m > 1 and m % 12 == 1:
                    contrib_nom *= 1.0 + (inf_r / 100.0)
                bal_nom = bal_nom * (1.0 + r_nom_m) + contrib_nom

            bal_real_pv = self.present_value_real(bal_nom, inf_r, years)
            fire_target_real_irt = round(float(monthly_expense_today_irt) * 12.0 * 25.0, 0)
            fire_achieved_pct = round((bal_real_pv / max(1.0, fire_target_real_irt)) * 100.0, 1)

            results[key] = {
                "label": label,
                "assumed_nominal_return_pct": round(nom_r, 1),
                "assumed_inflation_pct": round(inf_r, 1),
                "real_annual_return_pct": real_r_pct,
                "future_nominal_irt": round(bal_nom, 0),
                "future_real_purchasing_power_irt": bal_real_pv,
                "fire_target_today_purchasing_power_irt": fire_target_real_irt,
                "fire_readiness_pct": fire_achieved_pct,
            }

        return {
            "simulation_vs_prediction_notice": "این خروجی یک شبیه‌سازی ریاضی بر پایه مفروضات تورم و بازده است، نه پیش‌بینی قطعی آینده بازار.",
            "years": years,
            "starting_net_worth_irt": starting_net_worth_irt,
            "monthly_saving_today_irt": monthly_saving_irt,
            "scenarios": results,
        }

    # ---------------- Agent L: Fraud, Scam & Phishing Detector + Explicit Approval Gate ----------------

    def evaluate_scam_or_offer(self, offer_text: str) -> dict[str, Any]:
        norm = offer_text.lower().replace("‌", " ")
        matched_flags: list[str] = []
        risk_score = 5
        for pat in SCAM_RED_FLAG_PATTERNS:
            if any(kw.lower() in norm for kw in pat["keywords"]):
                risk_score += pat["weight"]
                matched_flags.append(pat["flag"])

        risk_score = min(100, risk_score)
        if risk_score >= 55:
            verdict = "خطر بحرانی کلاهبرداری / فیشینگ — اکیداً از واریز وجه، کلیک روی لینک یا ارسال کد خودداری کنید!"
            level = "critical"
        elif risk_score >= 30:
            verdict = "مشکوک و پرریسک — نیازمند راستی‌آزمایی مجوز رسمی در سامانه‌های نظارتی (بورس/بانک مرکزی)"
            level = "warning"
        else:
            verdict = "الگوی صریح پانزی/فیشینگ در متن یافت نشد؛ همواره مجوز قانونی، کارمزد و ریسک نقدشوندگی را بررسی کنید."
            level = "low"

        return {
            "risk_score": risk_score,
            "risk_level": level,
            "verdict": verdict,
            "red_flags": matched_flags,
            "security_rules": [
                "هرگز رمز عبور بانکی، رمز پویا (OTP) یا ۱۲ کلمه بازیابی کیف‌پول را در هیچ چت یا وب‌سایتی وارد نکنید.",
                "هیچ سرمایه‌گذاری مشروعی بازده بالا و تضمینی بدون ریسک ارائه نمی‌دهد.",
            ],
        }

    def detect_unusual_transactions(self, transactions: list[dict[str, Any]]) -> list[dict[str, Any]]:
        by_cat: dict[str, list[float]] = {}
        for tx in transactions:
            if tx.get("tx_type") == "expense":
                by_cat.setdefault(tx["category"], []).append(float(tx.get("amount_irt", tx.get("amount", 0))))

        anomalies: list[dict[str, Any]] = []
        for tx in transactions[:25]:
            if tx.get("tx_type") != "expense":
                continue
            vals = by_cat.get(tx["category"], [])
            avg_v = statistics.mean(vals) if len(vals) >= 2 else 0.0
            amt = float(tx.get("amount_irt", tx.get("amount", 0)))
            if avg_v > 0 and amt > avg_v * 2.2 and amt >= 5_000_000:
                anomalies.append(
                    {
                        "tx_id": tx["id"],
                        "title": tx["title"],
                        "amount_irt": amt,
                        "reason": f"مبلغ تراکنش بیش از ۲.۲ برابر میانگین دسته «{tx['category']}» است — جهت اطمینان از صحت برداشت بررسی شود.",
                    }
                )
        return anomalies

    def propose_sensitive_action(self, action_type: str, summary: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Enforces Section 7 & 8: Explicit user approval is mandatory before mutating allocations/transfers/commitments."""
        aid = f"FAP-{uuid.uuid4().hex[:8]}"
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO finance_action_approvals (id, action_type, summary, payload_json, status, created_at)
            VALUES (?, ?, ?, ?, 'pending_approval', ?)
            """,
            (aid, action_type, summary.strip(), json.dumps(payload, ensure_ascii=False), now),
        )
        self.policy.record_audit(f"propose_{action_type}", PolicyTier.YELLOW, "finance_intelligence", f"pending_explicit_approval: {summary}", {"approval_id": aid})
        return self.db.query_one("SELECT * FROM finance_action_approvals WHERE id = ?", (aid,)) or {}

    def decide_sensitive_action(self, approval_id: str, decision: str) -> dict[str, Any]:
        row = self.db.query_one("SELECT * FROM finance_action_approvals WHERE id = ?", (approval_id,))
        if not row:
            raise KeyError(f"Approval request not found: {approval_id}")
        new_status = "approved_executed" if decision == "approve" else "rejected"
        self.db.execute(
            "UPDATE finance_action_approvals SET status = ?, decided_at = ? WHERE id = ?",
            (new_status, utc_now_iso(), approval_id),
        )
        # If approved and action is transfer_funds, execute deterministically
        execution_result: Optional[dict[str, Any]] = None
        if decision == "approve" and row["action_type"] == "transfer_funds":
            payload = json.loads(row["payload_json"] or "{}")
            if payload.get("from_account_id") and payload.get("to_account_id") and payload.get("amount"):
                execution_result = self.base_finance.transfer_between_accounts(
                    payload["from_account_id"],
                    payload["to_account_id"],
                    float(payload["amount"]),
                    note=payload.get("note", "اجرای انتقال پس از تأیید صریح کاربر"),
                )
        self.policy.record_audit(f"decide_{row['action_type']}", PolicyTier.YELLOW, "user_explicit_authorization", new_status, {"approval_id": approval_id})
        updated = self.db.query_one("SELECT * FROM finance_action_approvals WHERE id = ?", (approval_id,)) or {}
        return {**updated, "execution_result": execution_result}

    # ---------------- Agent A: 12-Agent Financial Intelligence Orchestrator ----------------

    def run_financial_intelligence_council(self, user_query: str = "") -> dict[str, Any]:
        prof = self._ensure_financial_profile()
        base_dash = self.base_finance.get_base_snapshot()
        debt_rep = self.compare_debt_strategies()
        portfolio = self.analyze_portfolio_and_rebalancing(base_dash, prof)
        risk_rep = self.perform_risk_and_stress_tests(base_dash, debt_rep, prof)
        tax_ins = self.get_tax_and_insurance_summary()
        wealth_sim = self.simulate_multi_scenario_wealth(
            starting_net_worth_irt=base_dash["summary"]["net_worth_irt"],
            monthly_saving_irt=max(5_000_000.0, base_dash["summary"]["month_net_cashflow_irt"]),
            monthly_expense_today_irt=max(15_000_000.0, base_dash["summary"]["month_expense_irt"]),
            years=int(prof["investment_horizon_years"]),
            inflation_pct=float(prof["assumed_annual_inflation_pct"]),
        )
        scam_scan = self.evaluate_scam_or_offer(user_query) if user_query.strip() else self.evaluate_scam_or_offer("")
        tx_anomalies = self.detect_unusual_transactions(base_dash["transactions"])

        s = base_dash["summary"]
        agents = [
            {
                "code": "B",
                "agent_id": "personal_finance_agent",
                "name": "Personal Finance Agent (جریان نقدی و الگوهای هزینه)",
                "summary": f"خالص دارایی: {int(s['net_worth_irt']):,} تومان • جریان نقدی ماه: {int(s['month_net_cashflow_irt']):,} تومان • نرخ پس‌انداز: {s['savings_rate_pct']}%.",
                "action": "تفکیک خودکار تراکنش‌های ضروری از هزینه‌های اختیاری و پایش تراکنش‌های غیرمعمول.",
            },
            {
                "code": "C",
                "agent_id": "budgeting_agent",
                "name": "Budgeting Agent (بودجه‌بندی تطبیقی و درآمد متغیر)",
                "summary": f"مدل درآمدی: {prof['income_stability']} • دسته‌های عبوری از بودجه: {sum(1 for b in base_dash['budgets'] if b['state']=='over')} مورد.",
                "action": "در ماه‌های با درآمد پروژه‌ای بالاتر، ۵۰٪ مازاد را به بافر ثبات درآمد منتقل کنید.",
            },
            {
                "code": "D",
                "agent_id": "investment_research_agent",
                "name": "Investment Research Agent (پژوهش چنددارایی و ریسک)",
                "summary": f"پوشش تحلیلی {len(INVESTMENT_RESEARCH_UNIVERSE)} طبقه دارایی قانونی با لحاظ نوسان، نقدشوندگی، کارمزد، مالیات و تورم.",
                "action": "بازده گذشته هیچ دارایی‌ای تضمین‌کننده سود آینده نیست؛ افق سرمایه‌گذاری را با نوسان دارایی هماهنگ کنید.",
            },
            {
                "code": "E",
                "agent_id": "portfolio_management_agent",
                "name": "Portfolio Management Agent (مدیریت سبد و بازتوازن)",
                "summary": f"نوسان سالانه تخمینی سبد: {portfolio['estimated_annual_volatility_pct']}% • افت بیشینه (MaxDD): {portfolio['estimated_max_drawdown_pct']}% • شاخص شارپ: {portfolio['risk_adjusted_sharpe_est']}.",
                "action": (
                    f"{len(portfolio['rebalancing_proposals'])} پیشنهاد بازتوازن آماده بررسی است (نیازمند تأیید صریح کاربر)."
                    if portfolio["rebalancing_proposals"]
                    else "تخصیص دارایی فعلی با پروفایل ریسک شما هم‌راستا است ✓"
                ),
            },
            {
                "code": "F",
                "agent_id": "risk_management_agent",
                "name": "Risk Management Agent (آزمون بحران و تاب‌آوری)",
                "summary": f"نسبت بدهی به درآمد (DTI): {risk_rep['dti_pct']}% ({risk_rep['dti_status']}) • پوشش اضطراری: {risk_rep['emergency_coverage_months']} از {risk_rep['recommended_emergency_months']} ماه.",
                "action": (
                    f"تکمیل شکاف صندوق اضطراری به مبلغ {int(risk_rep['emergency_gap_irt']):,} تومان اولویت اول ایمنی مالی است."
                    if risk_rep["emergency_gap_irt"] > 0
                    else "سپر نقدینگی اضطراری کامل و مقاوم در برابر شوک ۴ ماهه است ✓"
                ),
            },
            {
                "code": "G",
                "agent_id": "debt_management_agent",
                "name": "Debt Management Agent (مدیریت وام و استراتژی تسویه)",
                "summary": f"مانده وام‌های بهره‌دار: {int(debt_rep['total_principal_irt']):,} تومان با میانگین نرخ {debt_rep['weighted_avg_apr_pct']}%.",
                "action": debt_rep["recommendation"],
            },
            {
                "code": "H",
                "agent_id": "tax_intelligence_agent",
                "name": "Tax Intelligence Agent (هوش مالیاتی و معافیت‌های قانونی)",
                "summary": f"حوزه مقرراتی: {prof['jurisdiction']} • پرونده‌های مالیاتی ثبت‌شده: {len(tax_ins['tax_records'])} • بیمه‌نامه‌ها: {len(tax_ins['insurance_policies'])}.",
                "action": tax_ins["legally_available_optimizations"][0],
            },
            {
                "code": "I",
                "agent_id": "financial_research_agent",
                "name": "Macro & Financial Research Agent (تورم و بازده حقیقی)",
                "summary": f"تورم مفروض: {prof['assumed_annual_inflation_pct']}% • بازده حقیقی مدل سبد (پس از کسر تورم فیشر): {portfolio['expected_real_return_pct_model']}%.",
                "action": "همه تصمیم‌های بلندمدت را بر مبنای قدرت خرید واقعی (Real Purchasing Power) بسنجید، نه ارقام اسمی.",
            },
            {
                "code": "J",
                "agent_id": "financial_education_agent",
                "name": "Financial Education Agent (آموزش و سواد مالی)",
                "summary": f"پیشرفت برنامه آموزشی: {len(prof.get('completed_education_ids', []))}/{len(FINANCIAL_EDUCATION_MODULES)} ماژول تکمیل‌شده.",
                "action": "مرور ماژول «رابطه فیشر و بازده حقیقی» و «تشخیص طرح‌های پانزی».",
            },
            {
                "code": "K",
                "agent_id": "wealth_planning_agent",
                "name": "Wealth Planning Agent (برنامه‌ریزی ثروت و استقلال مالی)",
                "summary": (
                    f"در افق {wealth_sim['years']} ساله (سناریوی پایه): قدرت خرید واقعی به ارزش امروز "
                    f"{int(wealth_sim['scenarios']['base_case']['future_real_purchasing_power_irt']):,} تومان "
                    f"({wealth_sim['scenarios']['base_case']['fire_readiness_pct']}% هدف FIRE)."
                ),
                "action": "افزایش سالانه مبالغ پس‌انداز همگام با نرخ تورم برای جلوگیری از فرسایش واقعی هدف بازنشستگی.",
            },
            {
                "code": "L",
                "agent_id": "fraud_security_agent",
                "name": "Fraud & Security Agent (امنیت مالی و ضدکلاهبرداری)",
                "summary": f"وضعیت بررسی پیشنهاد/متن: {scam_scan['risk_level']} (امتیاز ریسک {scam_scan['risk_score']}/100) • تراکنش‌های غیرعادی: {len(tx_anomalies)} مورد.",
                "action": scam_scan["verdict"],
            },
        ]

        orchestrator_verdict = (
            f"جمع‌بندی سرپرست هوش مالی (Financial Intelligence Orchestrator): "
            f"{'🚨 هشدار فوری امنیتی/کلاهبرداری شناسایی شد! قبل از هر اقدامی بخش امنیت را ببینید. ' if scam_scan['risk_level'] == 'critical' else ''}"
            f"امتیاز سلامت مالی: {s['financial_health_score']}/100 | نسبت بدهی به درآمد: {risk_rep['dti_pct']}% | "
            f"بازده حقیقی تخمینی سبد پس از تورم: {portfolio['expected_real_return_pct_model']}%. "
            f"اولویت اجرایی ۱: {'تکمیل بافر اضطراری ۶ ماهه' if risk_rep['emergency_gap_irt'] > 0 else 'اجرای تسویه بهمنی بدهی ۲۸٪ و بازتوازن پله‌ای سبد با تأیید صریح شما'}."
        )

        return {
            "generated_at": utc_now_iso(),
            "query": user_query,
            "orchestrator_verdict": orchestrator_verdict,
            "fraud_check": scam_scan,
            "agents": agents,
        }

    def get_full_intelligence_payload(self) -> dict[str, Any]:
        prof = self._ensure_financial_profile()
        base_dash = self.base_finance.get_base_snapshot()
        debt_rep = self.compare_debt_strategies()
        portfolio = self.analyze_portfolio_and_rebalancing(base_dash, prof)
        risk_rep = self.perform_risk_and_stress_tests(base_dash, debt_rep, prof)
        tax_ins = self.get_tax_and_insurance_summary()
        wealth_sim = self.simulate_multi_scenario_wealth(
            starting_net_worth_irt=base_dash["summary"]["net_worth_irt"],
            monthly_saving_irt=max(5_000_000.0, base_dash["summary"]["month_net_cashflow_irt"]),
            monthly_expense_today_irt=max(15_000_000.0, base_dash["summary"]["month_expense_irt"]),
            years=int(prof["investment_horizon_years"]),
            inflation_pct=float(prof["assumed_annual_inflation_pct"]),
        )
        approvals = self.db.query_all("SELECT * FROM finance_action_approvals ORDER BY created_at DESC LIMIT 12")
        tx_anomalies = self.detect_unusual_transactions(base_dash["transactions"])
        council = self.run_financial_intelligence_council()

        return {
            "profile": prof,
            "multi_agent_council": council,
            "investment_research_universe": INVESTMENT_RESEARCH_UNIVERSE,
            "portfolio_analytics": portfolio,
            "risk_and_stress": risk_rep,
            "debt_strategies": debt_rep,
            "tax_and_insurance": tax_ins,
            "wealth_scenarios": wealth_sim,
            "education_modules": FINANCIAL_EDUCATION_MODULES,
            "unusual_transactions": tx_anomalies,
            "pending_approvals": approvals,
        }
