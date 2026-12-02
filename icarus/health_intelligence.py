from __future__ import annotations

import json
import math
import re
import statistics
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from .config import IcarusSettings, utc_now_iso
from .db import IcarusDB
from .jalali import describe_date
from .policy import CapabilityPolicyEngine
from .tasks import UnifiedTaskAndDagEngine

# ---------------- Expanded 26-Biomarker Clinical Reference Catalog (Pillar 2 & 5) ----------------

EXTENDED_LAB_CATALOG: dict[str, dict[str, Any]] = {
    # CBC Panel
    "WBC": {"panel": "CBC (شمارش سلول‌های خونی)", "unit": "10^3/uL", "min": 4.0, "max": 10.5, "loinc": "6690-2", "fa": "گلبول سفید (WBC)", "aliases": ["wbc", "white blood cell", "گلبول سفید"]},
    "RBC": {"panel": "CBC (شمارش سلول‌های خونی)", "unit": "10^6/uL", "min": 4.2, "max": 5.9, "loinc": "789-8", "fa": "گلبول قرمز (RBC)", "aliases": ["rbc", "red blood cell", "گلبول قرمز"]},
    "Hemoglobin": {"panel": "CBC (شمارش سلول‌های خونی)", "unit": "g/dL", "min": 13.0, "max": 17.2, "loinc": "718-7", "fa": "هموگلوبین (Hb)", "aliases": ["hemoglobin", "hgb", "hb", "هموگلوبین"]},
    "Hematocrit": {"panel": "CBC (شمارش سلول‌های خونی)", "unit": "%", "min": 38.5, "max": 50.0, "loinc": "4544-3", "fa": "هماتوکریت (HCT)", "aliases": ["hematocrit", "hct", "هماتوکریت"]},
    "Platelets": {"panel": "CBC (شمارش سلول‌های خونی)", "unit": "10^3/uL", "min": 150.0, "max": 400.0, "loinc": "777-3", "fa": "پلاکت خون (PLT)", "aliases": ["platelets", "plt", "پلاکت"]},
    "MCV": {"panel": "CBC (شمارش سلول‌های خونی)", "unit": "fL", "min": 80.0, "max": 98.0, "loinc": "787-2", "fa": "حجم متوسط گلبول قرمز (MCV)", "aliases": ["mcv"]},
    # Glycemic & Metabolic
    "FBS (قند ناشتا)": {"panel": "متابولیک و قند", "unit": "mg/dL", "min": 70.0, "max": 99.0, "loinc": "1558-6", "fa": "قند خون ناشتا (FBS)", "aliases": ["fbs", "fasting glucose", "glucose", "قند ناشتا", "قند خون"]},
    "HbA1c": {"panel": "متابولیک و قند", "unit": "%", "min": 4.0, "max": 5.6, "loinc": "4548-4", "fa": "هموگلوبین گلیکوزیله (HbA1c)", "aliases": ["hba1c", "a1c", "قند سه ماهه", "قند سه‌ماهه"]},
    "Fasting Insulin": {"panel": "متابولیک و قند", "unit": "uIU/mL", "min": 2.5, "max": 12.0, "loinc": "20448-7", "fa": "انسولین ناشتا", "aliases": ["fasting insulin", "insulin", "انسولین"]},
    # Lipid & Cardiovascular
    "Total Cholesterol": {"panel": "چربی و سلامت قلب", "unit": "mg/dL", "min": 120.0, "max": 199.0, "loinc": "2093-3", "fa": "کلسترول کل", "aliases": ["total cholesterol", "chol", "cholesterol", "کلسترول کل"]},
    "LDL Cholesterol": {"panel": "چربی و سلامت قلب", "unit": "mg/dL", "min": 40.0, "max": 100.0, "loinc": "13457-7", "fa": "کلسترول بد (LDL)", "aliases": ["ldl", "ldl-c", "ldl cholesterol"]},
    "HDL Cholesterol": {"panel": "چربی و سلامت قلب", "unit": "mg/dL", "min": 45.0, "max": 90.0, "loinc": "2085-9", "fa": "کلسترول خوب (HDL)", "aliases": ["hdl", "hdl-c", "hdl cholesterol"]},
    "Triglycerides": {"panel": "چربی و سلامت قلب", "unit": "mg/dL", "min": 40.0, "max": 150.0, "loinc": "2571-8", "fa": "تری‌گلیسیرید (TG)", "aliases": ["triglycerides", "tg", "trigs", "تری گلیسیرید", "تری‌گلیسیرید"]},
    "hs-CRP": {"panel": "چربی و سلامت قلب", "unit": "mg/L", "min": 0.0, "max": 1.5, "loinc": "30522-7", "fa": "التهاب عروقی (hs-CRP)", "aliases": ["hs-crp", "crp"]},
    # Liver Function
    "ALT (SGPT)": {"panel": "آنزیم‌های کبدی", "unit": "U/L", "min": 7.0, "max": 40.0, "loinc": "1742-6", "fa": "آنزیم کبدی ALT (SGPT)", "aliases": ["alt", "sgpt"]},
    "AST (SGOT)": {"panel": "آنزیم‌های کبدی", "unit": "U/L", "min": 8.0, "max": 38.0, "loinc": "1920-8", "fa": "آنزیم کبدی AST (SGOT)", "aliases": ["ast", "sgot"]},
    "ALP": {"panel": "آنزیم‌های کبدی", "unit": "U/L", "min": 44.0, "max": 147.0, "loinc": "6768-6", "fa": "آلکالین فسفاتاز (ALP)", "aliases": ["alp", "alkaline phosphatase"]},
    # Kidney Function
    "Creatinine": {"panel": "عملکرد کلیه", "unit": "mg/dL", "min": 0.7, "max": 1.25, "loinc": "2160-0", "fa": "کراتینین (Cr)", "aliases": ["creatinine", "cr", "کراتینین"]},
    "BUN": {"panel": "عملکرد کلیه", "unit": "mg/dL", "min": 7.0, "max": 20.0, "loinc": "3094-0", "fa": "اوره خون (BUN)", "aliases": ["bun", "urea", "اوره"]},
    "Uric Acid": {"panel": "عملکرد کلیه", "unit": "mg/dL", "min": 3.5, "max": 7.0, "loinc": "3084-1", "fa": "اسید اوریک", "aliases": ["uric acid", "اسید اوریک"]},
    # Hormones & Micronutrients
    "TSH (تیروئید)": {"panel": "هورمون‌ها و ویتامین‌ها", "unit": "mIU/L", "min": 0.45, "max": 4.2, "loinc": "3016-3", "fa": "هورمون محرک تیروئید (TSH)", "aliases": ["tsh", "تیروئید"]},
    "Free T4": {"panel": "هورمون‌ها و ویتامین‌ها", "unit": "ng/dL", "min": 0.8, "max": 1.8, "loinc": "3024-7", "fa": "تیروکسین آزاد (Free T4)", "aliases": ["free t4", "ft4"]},
    "Vitamin D (25-OH)": {"panel": "هورمون‌ها و ویتامین‌ها", "unit": "ng/mL", "min": 30.0, "max": 80.0, "loinc": "1989-3", "fa": "ویتامین D (25-OH)", "aliases": ["vitamin d", "vit d", "25-oh", "ویتامین d", "ویتامین دی"]},
    "Ferritin": {"panel": "هورمون‌ها و ویتامین‌ها", "unit": "ng/mL", "min": 30.0, "max": 300.0, "loinc": "2276-4", "fa": "فریتین (ذخیره آهن)", "aliases": ["ferritin", "فریتین"]},
    "Vitamin B12": {"panel": "هورمون‌ها و ویتامین‌ها", "unit": "pg/mL", "min": 250.0, "max": 900.0, "loinc": "2132-9", "fa": "ویتامین B12", "aliases": ["vitamin b12", "b12", "ویتامین b12"]},
    "Morning Cortisol": {"panel": "هورمون‌ها و ویتامین‌ها", "unit": "ug/dL", "min": 6.0, "max": 21.0, "loinc": "2143-6", "fa": "کورتیزول صبحگاهی", "aliases": ["cortisol", "کورتیزول"]},
}

# ---------------- Scientific Evidence Base (Pillar 10: 5-Point Evidence Cards) ----------------

SCIENTIFIC_EVIDENCE_CARDS: list[dict[str, Any]] = [
    {
        "id": "ev-protein-hypertrophy",
        "topic": "پروتئین روزانه برای حفظ و ساخت توده عضلانی",
        "keywords": ["پروتئین", "عضله", "protein", "hypertrophy", "بدنسازی", "وی"],
        "recommendation": "مصرف ۱.۶ تا ۲.۲ گرم پروتئین به ازای هر کیلوگرم وزن بدن در روز، توزیع‌شده در ۳ تا ۴ وعده (هر وعده ۲۵ تا ۴۵ گرم).",
        "why": "سنتز پروتئین عضلانی (MPS) به آستانهٔ لوسین (~۲.۵ تا ۳ گرم در هر وعده) و کل دریافت روزانه اسیدهای آمینه ضروری وابسته است.",
        "evidence_strength": "سطح A — بسیار قوی (متاآنالیز ۴۹ کارآزمایی تصادفی‌شده کنترل‌شده)",
        "limitations": "در افراد دارای بیماری مزمن کلیوی (کاهش eGFR یا پروتئینوری) سقف پروتئین باید حتماً توسط نفرولوژیست محدود شود؛ در چاقی شدید بهتر است بر اساس وزن بدون چربی یا وزن هدف محاسبه شود.",
        "when_to_consult_specialist": "کراتینین بالا، eGFR زیر ۶۰، سابقه سنگ کلیه مکرر یا بیماری کبدی پیشرفته.",
        "references": [
            "Morton RW et al. Br J Sports Med. 2018;52(6):376-384 (PMID: 28698222)",
            "ISSN Position Stand: Protein and Exercise, J Int Soc Sports Nutr. 2017",
        ],
    },
    {
        "id": "ev-zone2-vo2max",
        "topic": "تمرین هوازی Zone 2 و VO2max به‌عنوان شاخص طول عمر",
        "keywords": ["هوازی", "قلبی", "vo2max", "zone 2", "دویدن", "طول عمر", "استقامت"],
        "recommendation": "ترکیب ۱۵۰ تا ۱۸۰ دقیقه تمرین هوازی شدت متوسط (Zone 2: امکان صحبت با جملات کوتاه) در هفته به همراه ۱ جلسه اینتروال کوتاه برای ارتقای VO2max.",
        "why": "چگالی میتوکندری، اکسیداسیون چربی پایه و ظرفیت قلبی‌تنفسی (VO2max) قوی‌ترین همبستگی معکوس را با مرگ‌ومیر به هر علت در مطالعات طولی نشان داده‌اند.",
        "evidence_strength": "سطح A — بسیار قوی (مطالعات کوهورت بزرگ بیش از ۱۲۰,۰۰۰ نفر + راهنمای AHA/ACSM)",
        "limitations": "افزایش ناگهانی حجم دویدن بیش از ۱۰٪ در هفته خطر آسیب تاندون و مفاصل را بالا می‌برد.",
        "when_to_consult_specialist": "درد یا فشار قفسه سینه هنگام فعالیت، سرگیجه، تپش قلب نامنظم یا فشار خون کنترل‌نشده بالای ۱۶۰/۱۰۰.",
        "references": [
            "Mandsager K et al. JAMA Netw Open. 2018;1(6):e183605 (PMID: 30646252)",
            "WHO 2020 Guidelines on Physical Activity and Sedentary Behaviour",
        ],
    },
    {
        "id": "ev-sleep-autoregulation",
        "topic": "تنظیم هوشمند بار تمرین بر اساس خواب و HRV (Adaptive Autoregulation)",
        "keywords": ["خواب", "ریکاوری", "hrv", "بیش تمرینی", "خستگی", "sleep", "recovery"],
        "recommendation": "در روزهایی که خواب شبانه زیر ۶ ساعت است یا HRV بیش از ۱.۵ انحراف معیار افت کرده، حجم تمرین سنگین (ست‌ها) را ۲۵ تا ۳۵ درصد کاهش دهید و از رسیدن به ناتوانی عضلانی کامل (RPE 10) خودداری کنید.",
        "why": "کم‌خوابی حاد هماهنگی عصبی‌عضلانی، گلیکوژن‌سازی مجدد و تحمل تاندونی را کاهش و کورتیزول پایه و ریسک آسیب را افزایش می‌دهد.",
        "evidence_strength": "سطح A/B — قوی (متاآنالیز تمرین هدایت‌شده با HRV و مطالعات محرومیت خواب ورزشی)",
        "limitations": "تک‌خوانش HRV نویز بالایی دارد؛ تصمیم‌گیری باید بر اساس میانگین متحرک ۷ روزه و خط پایه شخصی (Personal Baseline) باشد.",
        "when_to_consult_specialist": "بی‌خوابی مزمن بیش از ۳ هفته، خروپف شدید همراه با وقفه تنفسی (شک به آپنه خواب) یا خستگی مفرط مقاوم به استراحت.",
        "references": [
            "Düking P et al. HRV-Guided Training Meta-Analysis, Sports Med. 2021 (PMID: 33900579)",
            "Craven J et al. Effects of Acute Sleep Loss on Physical Performance, Sports Med. 2022",
        ],
    },
    {
        "id": "ev-creatine-monohydrate",
        "topic": "کراتین مونوهیدرات برای قدرت عضلانی و عملکرد شناختی",
        "keywords": ["کراتین", "creatine", "مکمل", "قدرت", "ذهن", "حافظه"],
        "recommendation": "مصرف روزانه ۳ تا ۵ گرم کراتین مونوهیدرات خالص همراه با آب کافی (بدون نیاز اجباری به فاز بارگیری سنگین).",
        "why": "ذخایر فسفوکراتین عضلات و مغز را افزایش داده و بازتولید سریع ATP در تمرین‌های انفجاری و شرایط خستگی شناختی/کم‌خوابی را تقویت می‌کند.",
        "evidence_strength": "سطح A — بسیار قوی (پرمطالعه‌ترین مکمل ورزشی تاریخ با صدها RCT)",
        "limitations": "باعث افزایش طبیعی ۰.۸ تا ۱.۵ کیلوگرم آب درون‌سلولی عضله می‌شود (که چربی نیست) و کراتینین سرم را به‌طور خوش‌خیم کمی بالا می‌برد (در تفسیر آزمایش کلیه باید لحاظ شود).",
        "when_to_consult_specialist": "بیماری زمینه‌ای کلیوی، مصرف داروهای نفروتوکسیک یا بارداری.",
        "references": [
            "Kreider RB et al. ISSN Position Stand: Safety and Efficacy of Creatine, JISSN 2017 (PMID: 28615996)",
        ],
    },
    {
        "id": "ev-fasting-metabolic",
        "topic": "تغذیه محدود به زمان (Intermittent Fasting 16:8 / 14:10)",
        "keywords": ["فستینگ", "روزه", "fasting", "16:8", "انسولین", "کاهش وزن"],
        "recommendation": "پنجره تغذیه ۸ تا ۱۰ ساعته (ترجیحاً هم‌راستا با روشنایی روز و شام زودتر) در صورتی که کل پروتئین روزانه تأمین شود.",
        "why": "به کنترل خودکار کالری دریافتی، بهبود حساسیت انسولینی شبانه و نظم ساعت زیستی محیطی کمک می‌کند، هرچند در کالری برابر، کاهش وزن آن مشابه رژیم استاندارد است.",
        "evidence_strength": "سطح B — متوسط تا قوی (RCTهای متابولیک ۶ تا ۱۲ ماهه)",
        "limitations": "پنجره خیلی کوتاه (مثلاً 20:4) رسیدن به سقف پروتئین عضله‌سازی را دشوار می‌کند و برای افراد دارای سابقه اختلال خوردن یا افت قند واکنشی مناسب نیست.",
        "when_to_consult_specialist": "دیابت تحت درمان با انسولین یا سولفونیل‌اوره، بارداری/شیردهی، کمبود وزن (BMI < 18.5) یا سابقه سنگ کیسه صفرا.",
        "references": [
            "Liu D et al. Calorie Restriction with or without Time-Restricted Eating, NEJM 2022 (PMID: 35443107)",
        ],
    },
]

# ---------------- Food-Drug & Supplement Interaction Rules (Pillar 4) ----------------

FOOD_DRUG_INTERACTION_RULES: list[dict[str, Any]] = [
    {
        "med_keywords": ["آهن", "فروس", "فریتین", "iron", "ferrous"],
        "food_triggers": ["چای", "قهوه", "اسپرسو", "شیر", "پنیر", "ماست", "دوغ", "لبنیات", "کلسیم"],
        "severity": "moderate",
        "interaction": "تانن‌های چای/قهوه و کلسیم لبنیات جذب آهن غیرهِم را تا ۵۰–۶۰٪ کاهش می‌دهند.",
        "actionable_rule": "مکمل آهن را حداقل ۲ ساعت با چای، قهوه، لبنیات و مکمل کلسیم/منیزیم فاصله دهید؛ مصرف با مرکبات/ویتامین C جذب را افزایش می‌دهد.",
    },
    {
        "med_keywords": ["ویتامین d", "ویتامین d3", "vitamin d", "امگا", "omega"],
        "food_triggers": ["ناشتا", "بدون چربی"],
        "severity": "info",
        "interaction": "ویتامین D3 و اسیدهای چرب امگا ۳ محلول در چربی هستند و در معده خالی جذب بهینه ندارند.",
        "actionable_rule": "همراه با وعده اصلی حاوی چربی سالم (تخم‌مرغ، روغن زیتون، گردو، ماهی یا ناهار) میل شود.",
    },
    {
        "med_keywords": ["لووتیروکسین", "levothyroxine", "تیروئید"],
        "food_triggers": ["قهوه", "شیر", "پنیر", "گردو", "فیبر", "اوتمیل", "آهن", "کلسیم", "منیزیم"],
        "severity": "high",
        "interaction": "غذا، قهوه، گردو، فیبر بالا و املاح دوظرفیتی جذب روده‌ای هورمون تیروئید را به‌شدت مختل می‌کنند.",
        "actionable_rule": "صبح ناشتا فقط با یک لیوان آب و ۳۰ تا ۶۰ دقیقه قبل از صبحانه/قهوه (و ۴ ساعت فاصله با آهن/کلسیم/منیزیم) مصرف شود.",
    },
    {
        "med_keywords": ["آتورواستاتین", "سیمواستاتین", "استاتین", "statin", "atorvastatin"],
        "food_triggers": ["گریپ‌فروت", "گریپ فروت", "grapefruit"],
        "severity": "high",
        "interaction": "مهار آنزیم CYP3A4 روده‌ای توسط گریپ‌فروت غلظت خونی استاتین و خطر درد/آسیب عضلانی را افزایش می‌دهد.",
        "actionable_rule": "در دوره مصرف استاتین‌های حساس به CYP3A4 از مصرف آب یا میوه گریپ‌فروت خودداری کنید.",
    },
    {
        "med_keywords": ["وارفارین", "warfarin"],
        "food_triggers": ["اسفناج", "جعفری", "کلم", "سبزی خوردن", "امگا ۳", "امگا"],
        "severity": "high",
        "interaction": "نوسان شدید دریافت ویتامین K (سبزیجات برگ سبز تیره) یا دوز بالای امگا ۳ می‌تواند INR و ریسک انعقادی/خون‌ریزی را تغییر دهد.",
        "actionable_rule": "مقدار مصرف سبزیجات برگ سبز را در طول هفته ثابت نگه دارید و هر مکمل جدید را با پزشک هماهنگ کنید.",
    },
    {
        "med_keywords": ["منیزیم", "magnesium"],
        "food_triggers": ["آنتی بیوتیک", "سیپروفلوکساسین", "داکسی سایکلین", "آهن"],
        "severity": "moderate",
        "interaction": "یون منیزیم با برخی آنتی‌بیوتیک‌ها (فلوروکینولون/تتراسایکلین) و آهن کمپلکس نامحلول می‌سازد.",
        "actionable_rule": "منیزیم گلیسینات را شب ۱ ساعت قبل از خواب و با حداقل ۲ تا ۳ ساعت فاصله از آنتی‌بیوتیک یا آهن مصرف کنید.",
    },
]

# ---------------- Micronutrient Heuristics for Iranian Foods (Pillar 4) ----------------

MICRONUTRIENT_PRESETS: dict[str, dict[str, float]] = {
    "تخم": {"fiber_g": 0.0, "sodium_mg": 140, "potassium_mg": 138, "iron_mg": 1.8, "calcium_mg": 56, "magnesium_mg": 12},
    "اوتمیل": {"fiber_g": 8.2, "sodium_mg": 90, "potassium_mg": 340, "iron_mg": 3.4, "calcium_mg": 120, "magnesium_mg": 110},
    "سنگک": {"fiber_g": 6.5, "sodium_mg": 420, "potassium_mg": 260, "iron_mg": 2.9, "calcium_mg": 210, "magnesium_mg": 75},
    "جوجه": {"fiber_g": 1.5, "sodium_mg": 580, "potassium_mg": 620, "iron_mg": 2.1, "calcium_mg": 45, "magnesium_mg": 58},
    "چلوکباب": {"fiber_g": 2.2, "sodium_mg": 790, "potassium_mg": 680, "iron_mg": 4.8, "calcium_mg": 55, "magnesium_mg": 64},
    "سینه مرغ": {"fiber_g": 2.5, "sodium_mg": 310, "potassium_mg": 590, "iron_mg": 1.6, "calcium_mg": 38, "magnesium_mg": 54},
    "قرمه سبزی": {"fiber_g": 9.4, "sodium_mg": 690, "potassium_mg": 880, "iron_mg": 5.6, "calcium_mg": 165, "magnesium_mg": 98},
    "قیمه": {"fiber_g": 7.8, "sodium_mg": 660, "potassium_mg": 740, "iron_mg": 4.2, "calcium_mg": 80, "magnesium_mg": 76},
    "سالاد": {"fiber_g": 5.8, "sodium_mg": 290, "potassium_mg": 520, "iron_mg": 1.9, "calcium_mg": 115, "magnesium_mg": 48},
    "ماهی": {"fiber_g": 1.0, "sodium_mg": 340, "potassium_mg": 720, "iron_mg": 1.5, "calcium_mg": 45, "magnesium_mg": 68},
    "ماست": {"fiber_g": 2.4, "sodium_mg": 110, "potassium_mg": 380, "iron_mg": 0.5, "calcium_mg": 290, "magnesium_mg": 36},
}

BREATHWORK_PROTOCOLS: list[dict[str, Any]] = [
    {
        "id": "physiological-sigh",
        "title": "آه فیزیولوژیک (کاهش فوری استرس در ۹۰ ثانیه)",
        "pattern_sec": {"inhale_1": 2, "inhale_topup": 1, "exhale": 6, "hold": 0},
        "summary": "دو دم پیاپی از بینی (دم عمیق + یک دم کوتاه تکمیلی) و بازدم طولانی و آرام از دهان برای فعال‌سازی سریع عصب واگ.",
        "best_for": "استرس حاد، تپش قلب ناشی از اضطراب، قبل از جلسات حساس",
    },
    {
        "id": "box-breathing",
        "title": "تنفس مربعی (Box Breathing 4-4-4-4)",
        "pattern_sec": {"inhale": 4, "hold_in": 4, "exhale": 4, "hold_out": 4},
        "summary": "۴ ثانیه دم، ۴ ثانیه مکث، ۴ ثانیه بازدم، ۴ ثانیه مکث؛ تثبیت تمرکز شناختی و تعادل اتونوم.",
        "best_for": "افزایش تمرکز عمیق قبل از کار فکری یا تمرین ورزشی",
    },
    {
        "id": "4-7-8-sleep",
        "title": "تنفس ۴-۷-۸ (آماده‌سازی خواب شبانه)",
        "pattern_sec": {"inhale": 4, "hold_in": 7, "exhale": 8, "hold_out": 0},
        "summary": "بازدم دو برابر دم برای کاهش ضربان قلب استراحت و تسهیل ورود به خواب عمیق.",
        "best_for": "۳۰ دقیقه قبل از خواب یا بیداری نیمه‌شب",
    },
]


class PersonalHumanHealthIntelligenceEngine:
    """
    12-Pillar Multi-Agent Personal Human Health Intelligence System:
    1. Health Intelligence Core & Longitudinal Health Record (with epistemic separation)
    2. Preventive Medicine, Personal Baseline & Early Warning Anomaly Detection
    3. AI Personal Trainer (Adaptive Readiness Modulation, Set/Rep/RPE/1RM & Overtraining ACWR)
    4. AI Nutritionist (BMR/TDEE, Micronutrients, Iranian Swaps & Food-Drug Interaction Engine)
    5. Bio-Lab Smart OCR/Text Parser, Cross-Biomarker Ratios & Physician Question Generator
    6. Sleep, Circadian Regularity & HRV Recovery Analytics
    7. Mental Health, Burnout Index, Cognitive Coupling & Guided Breathwork
    8. Vision Biomechanics, Posture & Movement Form Studio (Non-diagnostic estimation)
    9. Wearables, IoT Sensor Streams & HL7 FHIR R4 Bundle Export/Import
    10. Scientific Intelligence & 5-Point Evidence Checker
    11. Explainable AI (XAI Decision Trace) & Deterministic Emergency Red-Flag Safety Engine
    12. Digital Human Twin & Multi-Scenario What-If Physiological Simulator
    """

    def __init__(
        self,
        db: IcarusDB,
        settings: IcarusSettings,
        policy: CapabilityPolicyEngine,
        tasks: UnifiedTaskAndDagEngine,
        base_health: Any,
    ) -> None:
        self.db = db
        self.settings = settings
        self.policy = policy
        self.tasks = tasks
        self.base_health = base_health

    def seed_extended_demo_if_empty(self) -> None:
        if self.db.query_one("SELECT id FROM health_strength_sets LIMIT 1"):
            return
        today = datetime.now(timezone.utc).date()
        today_iso = today.isoformat()
        now = utc_now_iso()

        # Longitudinal Medical History (Pillar 1)
        history_seed = [
            ("condition", "کمبود مرزی ویتامین D", "active_monitoring", "2026-09-15", "clinical_observation", "در آزمایش پاییز سطح 24.5 ng/mL مشاهده شد؛ تحت مکمل‌یاری روزانه."),
            ("allergy", "حساسیت فصلی خفیف (گرده بهاری)", "seasonal", "2020-04-01", "self_reported", "بدون آنافیلاکسی؛ کنترل با شست‌وشوی بینی."),
            ("family_history", "سابقه فشارخون در خانواده پدری", "preventive_watch", "", "confirmed_diagnosis", "اهمیت کنترل سدیم رژیم، ورزش هوازی و پایش دوره‌ای فشارخون."),
            ("screening", "چکاپ جامع سالانه خون و چربی", "due_in_60_days", "2026-06-10", "clinical_observation", "تکرار Vitamin D، CBC و پنل متابولیک."),
        ]
        for rtype, title, status, onset, cert, notes in history_seed:
            self.add_medical_history(
                record_type=rtype,
                title=title,
                severity_or_status=status,
                onset_date=onset,
                certainty_level=cert,
                notes=notes,
            )

        # Strength Sets (Pillar 3)
        strength_seed = [
            (today_iso, "اسکات هالتر از پشت (Back Squat)", "پا و سرینی", 4, 8, 85.0, 8.0, 120),
            (today_iso, "پرس سینه دمبل (Dumbbell Bench Press)", "سینه و جلوشانه", 4, 10, 60.0, 7.5, 90),
            ((today - timedelta(days=2)).isoformat(), "ددلیفت رومانیایی (RDL)", "همسترینگ و زنجیره پشتی", 3, 10, 80.0, 7.5, 120),
            ((today - timedelta(days=2)).isoformat(), "زیربغل سیم‌کش / بارفیکس", "پشت و زیربغل", 4, 10, 65.0, 8.0, 90),
        ]
        for d_iso, ex, mg, sets_c, reps, w_kg, rpe, rest_s in strength_seed:
            self.log_strength_set(
                exercise_name=ex,
                muscle_group=mg,
                sets_count=sets_c,
                reps=reps,
                weight_kg=w_kg,
                rpe=rpe,
                rest_seconds=rest_s,
                iso_date=d_iso,
            )

        # Mental, Cognitive & HRV 7-day history (Pillar 6 & 7)
        hrvs = [56.0, 58.0, 61.0, 52.0, 60.0, 63.0, 59.0]
        focuses = [7, 8, 8, 6, 8, 9, 8]
        moods = [7, 8, 8, 6, 8, 8, 8]
        for idx in range(7):
            d_iso = (today - timedelta(days=6 - idx)).isoformat()
            self.log_mental_recovery(
                iso_date=d_iso,
                mood_score=moods[idx],
                anxiety_level=3 if idx != 3 else 5,
                burnout_score=3 if idx != 3 else 5,
                focus_quality=focuses[idx],
                mental_energy=focuses[idx],
                hrv_ms=hrvs[idx],
                sleep_bedtime="23:20" if idx != 3 else "01:10",
                sleep_waketime="07:00",
                breathwork_minutes=8 if idx >= 4 else 0,
            )

        # Posture & Biomechanics Baseline Scan (Pillar 8)
        self.log_posture_scan(
            scan_type="posture_static",
            head_forward_deg=11.5,
            shoulder_symmetry_score=87,
            hip_alignment_score=91,
            notes="جلوآمدگی خفیف سر ناشی از کار طولانی با لپ‌تاپ؛ نیازمند تمرین Chin Tuck و کشش سینه‌ای.",
        )

        # Wearable & IoT Sample Streams (Pillar 9)
        wearable_seed = [
            ("Apple Watch / HealthKit", "apple_healthkit", "hrv_sdnn", 59.0, "ms"),
            ("Apple Watch / HealthKit", "apple_healthkit", "resting_heart_rate", 62.0, "bpm"),
            ("Omron BLE Cuff", "ble_sensor", "blood_pressure_systolic", 118.0, "mmHg"),
            ("Smart Scale BIA", "ble_sensor", "weight", 76.5, "kg"),
        ]
        for dev, prot, mtype, val, unit in wearable_seed:
            self.db.execute(
                """
                INSERT INTO health_wearable_streams (id, measured_at, source_device, protocol, metric_type, value, unit, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (f"WRB-{uuid.uuid4().hex[:8]}", now, dev, prot, mtype, val, unit, "{}"),
            )

    # ---------------- Pillar 1 & 2: Longitudinal Record, Personal Baseline & Safety ----------------

    def add_medical_history(
        self,
        *,
        record_type: str,
        title: str,
        severity_or_status: str = "active",
        onset_date: str = "",
        certainty_level: str = "self_reported",
        notes: str = "",
    ) -> dict[str, Any]:
        hid = f"MHX-{uuid.uuid4().hex[:8]}"
        self.db.execute(
            """
            INSERT INTO health_medical_history
            (id, record_type, title, severity_or_status, onset_date, certainty_level, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (hid, record_type, title.strip(), severity_or_status, onset_date, certainty_level, notes.strip(), utc_now_iso()),
        )
        return self.db.query_one("SELECT * FROM health_medical_history WHERE id = ?", (hid,)) or {}

    def list_medical_history(self) -> list[dict[str, Any]]:
        certainty_labels = {
            "confirmed_diagnosis": "تشخیص قطعی پزشک",
            "clinical_observation": "مشاهده آزمایشگاهی/کلینیکی",
            "self_reported": "گزارش شخصی کاربر",
            "hypothesis": "فرضیه نیازمند بررسی تخصصی",
        }
        rows = self.db.query_all("SELECT * FROM health_medical_history ORDER BY created_at DESC")
        return [
            {**r, "certainty_label_fa": certainty_labels.get(r["certainty_level"], "گزارش شخصی")}
            for r in rows
        ]

    def compute_personal_baseline(self) -> dict[str, Any]:
        """Computes rolling personal baselines (mean ± SD) and detects early-warning deviations."""
        daily_rows = self.db.query_all("SELECT * FROM health_daily_logs ORDER BY iso_date DESC LIMIT 21")
        vital_rows = self.db.query_all("SELECT * FROM health_vitals ORDER BY recorded_at DESC LIMIT 21")
        mental_rows = self.db.query_all("SELECT * FROM health_mental_logs ORDER BY iso_date DESC LIMIT 21")

        def _stat(vals: list[float]) -> dict[str, float]:
            clean = [float(v) for v in vals if v is not None]
            if not clean:
                return {"latest": 0.0, "mean": 0.0, "std": 0.0, "delta": 0.0}
            mean_v = statistics.mean(clean)
            std_v = statistics.pstdev(clean) if len(clean) > 1 else 0.0
            latest_v = clean[0]
            return {
                "latest": round(latest_v, 1),
                "mean": round(mean_v, 1),
                "std": round(std_v, 2),
                "delta": round(latest_v - mean_v, 1),
            }

        sleep_b = _stat([r["sleep_hours"] for r in daily_rows])
        steps_b = _stat([r["steps"] for r in daily_rows])
        hr_b = _stat([r["heart_rate_bpm"] for r in vital_rows if r.get("heart_rate_bpm")])
        sys_b = _stat([r["systolic_bp"] for r in vital_rows if r.get("systolic_bp")])
        weight_b = _stat([r["weight_kg"] for r in vital_rows if r.get("weight_kg")])
        hrv_b = _stat([r["hrv_ms"] for r in mental_rows if r.get("hrv_ms")])

        anomalies: list[dict[str, Any]] = []
        if sleep_b["mean"] > 0 and sleep_b["delta"] <= -1.0:
            anomalies.append(
                {
                    "metric": "خواب شبانه",
                    "severity": "warning",
                    "detail": f"خواب آخرین شب ({sleep_b['latest']}h) به اندازه {abs(sleep_b['delta'])} ساعت پایین‌تر از خط پایه شخصی شما ({sleep_b['mean']}h) است.",
                    "epistemic": "مشاهده سری زمانی فردی",
                }
            )
        if hr_b["mean"] > 0 and hr_b["delta"] >= 6.0:
            anomalies.append(
                {
                    "metric": "ضربان قلب استراحت (RHR)",
                    "severity": "warning",
                    "detail": f"ضربان استراحت ({hr_b['latest']} bpm) نسبت به میانگین پایه شما ({hr_b['mean']} bpm) افزایش یافته؛ نشانه احتمالی خستگی سیستم عصبی، کم‌آبی یا شروع عفونت خفیف.",
                    "epistemic": "سیگنال هشدار زودهنگام (غیرتشخیصی)",
                }
            )
        if hrv_b["mean"] > 0 and hrv_b["delta"] <= -7.0:
            anomalies.append(
                {
                    "metric": "تغییرپذیری ضربان قلب (HRV)",
                    "severity": "warning",
                    "detail": f"HRV امروز ({hrv_b['latest']} ms) پایین‌تر از خط پایه شخصی ({hrv_b['mean']} ms) است؛ کاهش شدت تمرین سنگین توصیه می‌شود.",
                    "epistemic": "مدل فیزیولوژی ورزشی",
                }
            )

        return {
            "sleep_hours": sleep_b,
            "steps": steps_b,
            "resting_hr_bpm": hr_b,
            "systolic_bp_mmhg": sys_b,
            "weight_kg": weight_b,
            "hrv_ms": hrv_b,
            "early_warnings": anomalies,
        }

    def get_preventive_screenings(self, prof: dict[str, Any]) -> list[dict[str, Any]]:
        age = int(prof.get("age", 30))
        sex = prof.get("sex", "male")
        items = [
            {
                "title": "پنل کامل متابولیک، چربی و قند (FBS, HbA1c, Lipid Profile)",
                "cadence": "سالانه" if age >= 30 else "هر ۲ سال",
                "reason": "پایش پیشگیرانه مقاومت به انسولین و ریسک قلبی‌عروقی پیش از بروز علائم.",
                "priority": "high",
            },
            {
                "title": "شمارش کامل خون، ذخایر آهن، ویتامین D و B12 (CBC, Ferritin, 25-OH-D)",
                "cadence": "هر ۶ تا ۱۲ ماه",
                "reason": "پایش انرژی سلولی، کم‌خونی مخفی و ایمنی (به‌ویژه با سابقه نوسان ویتامین D).",
                "priority": "high",
            },
            {
                "title": "عملکرد کبد، کلیه و تیروئید (ALT, AST, Cr, eGFR, TSH)",
                "cadence": "سالانه",
                "reason": "ارزیابی سلامت متابولیک پایه و ایمنی مصرف مکمل‌های ورزشی.",
                "priority": "normal",
            },
            {
                "title": "اندازه‌گیری استاندارد فشار خون خانگی و سلامت دهان/دندان",
                "cadence": "فشارخون ماهانه • دندان‌پزشکی هر ۶ ماه",
                "reason": "التهاب لثه و پرفشاری خون خاموش از عوامل قابل‌پیشگیری بیماری عروقی هستند.",
                "priority": "normal",
            },
        ]
        if age >= 40:
            items.append(
                {
                    "title": "ارزیابی جامع ریسک ده ساله قلبی و غربالگری گوارشی/چشمی متناسب با سن",
                    "cadence": "طبق پروتکل سن بالای ۴۰ سال",
                    "reason": "تشخیص زودهنگام تغییرات عروقی و متابولیک دهه پنجم زندگی.",
                    "priority": "high",
                }
            )
        if sex == "female":
            items.append(
                {
                    "title": "غربالگری تخصصی سلامت بانوان و پایش دقیق‌تر فریتین/تیروئید",
                    "cadence": "سالانه با نظر پزشک متخصص",
                    "reason": "پیشگیری هدفمند کم‌خونی فقر آهن و غربالگری‌های دوره‌ای استاندارد.",
                    "priority": "high",
                }
            )
        return items

    def evaluate_emergency_red_flags(self, symptom_text: str = "") -> dict[str, Any]:
        """Deterministic medical safety rule engine (Pillar 11 & 16 — never delegated solely to LLM guesswork)."""
        latest_v = self.db.query_one("SELECT * FROM health_vitals ORDER BY recorded_at DESC LIMIT 1") or {}
        triggers: list[dict[str, str]] = []

        sys_bp = latest_v.get("systolic_bp")
        dia_bp = latest_v.get("diastolic_bp")
        spo2 = latest_v.get("spo2_pct")
        gluc = latest_v.get("blood_glucose_mg_dl")
        hr = latest_v.get("heart_rate_bpm")

        if (sys_bp and sys_bp >= 180) or (dia_bp and dia_bp >= 120):
            triggers.append(
                {
                    "code": "HYPERTENSIVE_CRISIS",
                    "title": f"فشار خون در محدوده بحرانی ({sys_bp}/{dia_bp} mmHg)",
                    "action": "فوراً فعالیت بدنی را متوقف کنید، ۵ دقیقه در وضعیت نشسته استراحت و مجدداً اندازه بگیرید؛ در صورت تداوم یا همراهی با سردرد، تاری دید، درد سینه یا تنگی نفس فوراً به اورژانس مراجعه کنید.",
                }
            )
        if spo2 and spo2 < 92:
            triggers.append(
                {
                    "code": "HYPOXEMIA_ALERT",
                    "title": f"افت اشباع اکسیژن خون ({spo2}%)",
                    "action": "گرم‌بودن انگشت و قرارگیری صحیح پالس‌اکسی‌متر را بررسی کنید؛ در صورت تکرار عدد زیر ۹۲٪ یا وجود تنگی نفس، ارزیابی فوری پزشکی/اورژانس الزامی است.",
                }
            )
        if gluc and (gluc < 54 or gluc > 300):
            triggers.append(
                {
                    "code": "GLYCEMIC_EMERGENCY",
                    "title": f"قند خون خارج از مرز ایمن ({gluc} mg/dL)",
                    "action": "در افت شدید قند (<54) در صورت هوشیاری ۱۵ گرم کربوهیدرات سریع‌الجذب مصرف و پس از ۱۵ دقیقه بازسنجی کنید؛ در قند بالای ۳۰۰ یا علائم گیجی/تهوع سریعاً به مراکز درمانی مراجعه نمایید.",
                }
            )
        if hr and hr > 135:
            triggers.append(
                {
                    "code": "RESTING_TACHYCARDIA",
                    "title": f"ضربان قلب بسیار بالا در استراحت ({hr} bpm)",
                    "action": "اگر این عدد در حالت استراحت کامل ثبت شده (نه بلافاصله پس از ورزش)، نیاز به بررسی پزشکی دارد.",
                }
            )

        red_keywords = [
            ("درد قفسه سینه", "علائم درد یا فشار قفسه سینه نیازمند تماس فوری با اورژانس (۱۱۵) و رد علل حاد قلبی است."),
            ("تنگی نفس شدید", "تنگی نفس ناگهانی یا پیش‌رونده علامت هشدار اورژانسی است."),
            ("بی حسی صورت", "علائم عصبی ناگهانی (بی‌حسی یک‌طرفه، اختلال تکلم، افتادگی صورت) نیازمند اعزام فوری اورژانسی است."),
            ("غش", "سنکوپ یا از دست رفتن هوشیاری نیازمند ارزیابی فوری قلبی و عصبی است."),
        ]
        norm_sym = symptom_text.replace("‌", " ").strip()
        for kw, msg in red_keywords:
            if kw in norm_sym:
                triggers.append({"code": "SYMPTOM_RED_FLAG", "title": f"علامت هشدار: {kw}", "action": msg})

        return {
            "status": "emergency_alert" if triggers else "clear",
            "disclaimer": "این موتور قوانین ایمنی صرفاً جهت هشدار زودهنگام است و جایگزین تشخیص پزشک یا اورژانس ۱۱۵ نیست.",
            "triggers": triggers,
        }

    # ---------------- Pillar 3: AI Personal Trainer (Sets, 1RM, ACWR & Adaptive Plan) ----------------

    def log_strength_set(
        self,
        *,
        exercise_name: str,
        muscle_group: str = "full_body",
        sets_count: int = 3,
        reps: int = 10,
        weight_kg: float = 20.0,
        rpe: float = 7.5,
        rest_seconds: int = 90,
        notes: str = "",
        iso_date: Optional[str] = None,
    ) -> dict[str, Any]:
        d_iso = iso_date or datetime.now(timezone.utc).date().isoformat()
        # Epley 1RM formula (valid for reps <= 15, damped above)
        eff_reps = min(15, max(1, int(reps)))
        est_1rm = round(float(weight_kg) * (1.0 + eff_reps / 30.0), 1) if weight_kg > 0 else 0.0
        vol_kg = round(int(sets_count) * int(reps) * float(weight_kg), 1)
        sid = f"SET-{uuid.uuid4().hex[:8]}"
        self.db.execute(
            """
            INSERT INTO health_strength_sets
            (id, iso_date, exercise_name, muscle_group, sets_count, reps, weight_kg, rpe, rest_seconds, estimated_1rm, volume_kg, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (sid, d_iso, exercise_name.strip(), muscle_group, int(sets_count), int(reps), float(weight_kg), float(rpe), int(rest_seconds), est_1rm, vol_kg, notes, utc_now_iso()),
        )
        return self.db.query_one("SELECT * FROM health_strength_sets WHERE id = ?", (sid,)) or {}

    def get_trainer_analytics(self, goal: str = "hypertrophy", readiness_score: int = 80) -> dict[str, Any]:
        today = datetime.now(timezone.utc).date()
        sets_all = self.db.query_all("SELECT * FROM health_strength_sets ORDER BY iso_date DESC, created_at DESC LIMIT 40")
        workouts_28d = self.db.query_all(
            "SELECT * FROM health_workouts WHERE iso_date >= ? ORDER BY iso_date DESC",
            ((today - timedelta(days=27)).isoformat(),),
        )

        # Personal Records (PRs) by exercise
        prs: dict[str, dict[str, Any]] = {}
        for s in sets_all:
            ex = s["exercise_name"]
            if ex not in prs or s["estimated_1rm"] > prs[ex]["estimated_1rm"]:
                prs[ex] = {
                    "exercise_name": ex,
                    "muscle_group": s["muscle_group"],
                    "best_weight_kg": s["weight_kg"],
                    "reps": s["reps"],
                    "estimated_1rm": s["estimated_1rm"],
                    "iso_date": s["iso_date"],
                }

        # Acute:Chronic Workload Ratio (ACWR) for overtraining detection
        d7_cut = (today - timedelta(days=6)).isoformat()
        acute_load = sum(w["duration_minutes"] * (1.3 if w["intensity"] == "high" else 1.0 if w["intensity"] == "moderate" else 0.7) for w in workouts_28d if w["iso_date"] >= d7_cut)
        chronic_weekly_avg = max(45.0, sum(w["duration_minutes"] for w in workouts_28d) / 4.0)
        acwr = round(acute_load / chronic_weekly_avg, 2)
        if acwr > 1.5:
            load_status = "ریسک بالای بیش‌تمرینی (ACWR > 1.5) — کاهش حجم توصیه می‌شود"
        elif acwr >= 0.8:
            load_status = "منطقه بهینه پیشرفت ورزشی (Sweet Spot 0.8–1.3)"
        else:
            load_status = "حجم تمرین پایین‌تر از ظرفیت پایه — آماده افزایش تدریجی بار"

        adaptive_plan = self.generate_adaptive_workout_plan(goal=goal, readiness_score=readiness_score, acwr=acwr)
        return {
            "recent_sets": sets_all[:14],
            "personal_records": list(prs.values()),
            "weekly_tonnage_kg": round(sum(s["volume_kg"] for s in sets_all if s["iso_date"] >= d7_cut), 1),
            "acwr": acwr,
            "load_status": load_status,
            "adaptive_plan": adaptive_plan,
        }

    def generate_adaptive_workout_plan(self, *, goal: str = "hypertrophy", readiness_score: int = 80, acwr: float = 1.0) -> dict[str, Any]:
        """Autoregulates today's workout intensity/volume based on real daily Readiness, Sleep & ACWR."""
        daily = self.db.query_one(
            "SELECT * FROM health_daily_logs WHERE iso_date = ?",
            (datetime.now(timezone.utc).date().isoformat(),),
        ) or {"sleep_hours": 7.5, "stress_level": 3}

        sleep_h = float(daily.get("sleep_hours", 7.5))
        deload_factor = 1.0
        adjustment_reasons: list[str] = []

        if readiness_score < 60 or sleep_h < 6.2:
            deload_factor = 0.7
            adjustment_reasons.append(f"کاهش ۳۰٪ حجم ست‌ها و سقف RPE به ۶.۵ به علت امتیاز آمادگی {readiness_score}/100 و خواب {sleep_h} ساعت")
        elif acwr > 1.45:
            deload_factor = 0.75
            adjustment_reasons.append(f"تعدیل ۲۵٪ حجم تمرین برای پیشگیری از بیش‌تمرینی (نسبت بار حاد به مزمن ACWR={acwr})")
        else:
            adjustment_reasons.append(f"آمادگی زیستی مطلوب ({readiness_score}/100) و خواب {sleep_h} ساعت — اجرای کامل برنامه با اضافه‌بار تدریجی مجاز است")

        def _s(base_sets: int) -> int:
            return max(2, int(round(base_sets * deload_factor)))

        target_rpe = "6.5–7.0 (کنترل‌شده بدون ناتوانی)" if deload_factor < 1.0 else ("7.5–8.5" if goal != "strength" else "8.0–9.0")

        catalog_by_goal: dict[str, dict[str, Any]] = {
            "hypertrophy": {
                "title": "برنامه عضله‌سازی علمی (Hypertrophy Upper/Lower Split)",
                "exercises": [
                    {"name": "اسکات پا باز یا پرس پا", "sets": _s(4), "reps": "8-10", "rpe": target_rpe, "rest": "120s", "cue": "کنترل ۳ ثانیه‌ای بخش منفی حرکت، زانو هم‌راستا با پنجه"},
                    {"name": "پرس سینه دمبل میز با زاویه ۱۵ درجه", "sets": _s(4), "reps": "8-12", "rpe": target_rpe, "rest": "90s", "cue": "جمع‌کردن کتف‌ها روی نیمکت و بازدم در بخش مثبت"},
                    {"name": "زیربغل قایقی دست‌جمع (Row)", "sets": _s(3), "reps": "10-12", "rpe": target_rpe, "rest": "90s", "cue": "هدایت آرنج به سمت لگن بدون تاب‌دادن کمر"},
                    {"name": "نشر جانب دمبل + پلانک شکم", "sets": _s(3), "reps": "12-15 + 45s", "rpe": target_rpe, "rest": "60s", "cue": "ثبات مرکزی ستون فقرات"},
                ],
            },
            "fat_loss": {
                "title": "برنامه چربی‌سوزی با حفظ توده عضلانی (Metabolic Resistance + Zone 2)",
                "exercises": [
                    {"name": "اسکات گابلت دمبل", "sets": _s(3), "reps": "12-15", "rpe": target_rpe, "rest": "60s", "cue": "حفظ سینه بالا و تنفس منظم"},
                    {"name": "شنا سوئدی / پرس سینه + زیربغل تک‌دمبل (سوپرست)", "sets": _s(3), "reps": "10-12 هرکدام", "rpe": target_rpe, "rest": "75s", "cue": "حفظ ضربان در محدوده چربی‌سوزی"},
                    {"name": "ددلیفت رومانیایی دمبل", "sets": _s(3), "reps": "12", "rpe": target_rpe, "rest": "75s", "cue": "لولا شدن از مفصل ران (Hip Hinge)"},
                    {"name": "پیاده‌روی تند شیب‌دار یا دوچرخه Zone 2", "sets": 1, "reps": "25 دقیقه", "rpe": "6.0", "rest": "-", "cue": "ضربان ۶۵ تا ۷۵ درصد حداکثر"},
                ],
            },
            "strength": {
                "title": "برنامه افزایش قدرت عصبی‌عضلانی (Strength Foundation)",
                "exercises": [
                    {"name": "اسکات هالتر", "sets": _s(5), "reps": "5", "rpe": target_rpe, "rest": "180s", "cue": "تنفس شکمی (Bracing) قبل از هر تکرار"},
                    {"name": "پرس سینه هالتر", "sets": _s(4), "reps": "5", "rpe": target_rpe, "rest": "150s", "cue": "مسیر کنترل‌شده هالتر و ثبات پاها روی زمین"},
                    {"name": "بارفیکس یا زیربغل سنگین", "sets": _s(4), "reps": "6-8", "rpe": target_rpe, "rest": "120s", "cue": "دامنه حرکتی کامل کتف"},
                ],
            },
            "mobility_recovery": {
                "title": "ریکاوری فعال، تحرک‌پذیری مفاصل و اصلاح پوسچر",
                "exercises": [
                    {"name": "تحرک ستون فقرات سینه‌ای (Cat-Cow & Thoracic Openers)", "sets": 3, "reps": "10 تکرار آرام", "rpe": "4.0", "rest": "30s", "cue": "هماهنگ با بازدم عمیق"},
                    {"name": "Chin Tuck و کشش عضله سینه‌ای در چارچوب", "sets": 3, "reps": "30 ثانیه مکث", "rpe": "4.0", "rest": "30s", "cue": "اصلاح جلوآمدگی سر و گردن"},
                    {"name": "پیاده‌روی سبک در هوای آزاد", "sets": 1, "reps": "30 دقیقه", "rpe": "5.0", "rest": "-", "cue": "بهبود گردش خون و کاهش کورتیزول"},
                ],
            },
        }
        chosen_key = "mobility_recovery" if readiness_score < 45 else (goal if goal in catalog_by_goal else "hypertrophy")
        plan = catalog_by_goal[chosen_key]
        return {
            "goal": goal,
            "effective_mode": chosen_key,
            "title": plan["title"],
            "volume_multiplier": deload_factor,
            "exercises": plan["exercises"],
            "xai_trace": {
                "inputs_used": [f"readiness={readiness_score}", f"sleep_hours={sleep_h}", f"acwr={acwr}"],
                "confidence_pct": 89,
                "epistemic_type": "مدل خودتنظیمی فیزیولوژی ورزشی (Autoregulation)",
                "why": " ؛ ".join(adjustment_reasons),
            },
        }

    # ---------------- Pillar 4: AI Nutritionist, Micronutrients & Food-Drug Interactions ----------------

    def get_nutrition_intelligence(self, meals_today: list[dict[str, Any]], meds: list[dict[str, Any]], metabolic: dict[str, Any], prof: dict[str, Any]) -> dict[str, Any]:
        micro_totals = {"fiber_g": 0.0, "sodium_mg": 0.0, "potassium_mg": 0.0, "iron_mg": 0.0, "calcium_mg": 0.0, "magnesium_mg": 0.0}
        meal_titles: list[str] = []
        for m in meals_today:
            t = m.get("title", "")
            meal_titles.append(t)
            matched = False
            for kw, mic in MICRONUTRIENT_PRESETS.items():
                if kw in t:
                    matched = True
                    for k in micro_totals:
                        micro_totals[k] += mic[k]
            if not matched:
                micro_totals["fiber_g"] += 3.0
                micro_totals["sodium_mg"] += 380
                micro_totals["potassium_mg"] += 420
                micro_totals["iron_mg"] += 1.8
                micro_totals["calcium_mg"] += 90
                micro_totals["magnesium_mg"] += 45

        micro_rounded = {k: round(v, 1) for k, v in micro_totals.items()}
        micro_targets = {
            "fiber_g": 30.0,
            "sodium_mg_max": 2300.0,
            "potassium_mg": 3400.0,
            "iron_mg": 10.0 if prof.get("sex") == "male" else 18.0,
            "calcium_mg": 1000.0,
            "magnesium_mg": 400.0,
        }

        # Check active medications vs today's meals + general rules
        interactions: list[dict[str, Any]] = []
        combined_food_text = " ".join(meal_titles).lower()
        for med in meds:
            med_name_low = med.get("name", "").lower()
            for rule in FOOD_DRUG_INTERACTION_RULES:
                if any(mk in med_name_low for mk in rule["med_keywords"]):
                    triggered_today = [ft for ft in rule["food_triggers"] if ft in combined_food_text]
                    interactions.append(
                        {
                            "medication": med["name"],
                            "severity": rule["severity"],
                            "triggered_in_today_meals": triggered_today,
                            "interaction": rule["interaction"],
                            "actionable_rule": rule["actionable_rule"],
                        }
                    )

        tdee = int(metabolic.get("tdee_kcal", 2250))
        w_kg = float(metabolic.get("current_weight_kg", 75.0))
        diet_targets = {
            "fat_loss": {"kcal": max(1450, tdee - 420), "protein_g": round(w_kg * 2.0), "label": "رژیم کاهش چربی اصولی (-۴۲۰ kcal با حفظ عضله)"},
            "maintenance": {"kcal": tdee, "protein_g": round(w_kg * 1.7), "label": "رژیم تثبیت وزن و عملکرد شناختی پایدار"},
            "lean_bulk": {"kcal": tdee + 260, "protein_g": round(w_kg * 1.9), "label": "عضله‌سازی پاک (+۲۶۰ kcal مازاد کنترل‌شده)"},
        }

        budget_swaps = [
            {"expensive_or_heavy": "فیله گوساله یا استیک پرچرب", "smart_swap": "سینه مرغ، تخم‌مرغ کامل + عدسی یا تن ماهی آب‌نمکی شسته‌شده", "benefit": "کاهش ۵۵٪ هزینه به ازای هر گرم پروتئین و چربی اشباع کمتر"},
            {"expensive_or_heavy": "آووکادو و دانه چیا وارداتی", "smart_swap": "گردوی ایرانی، تخم شربتی، روغن زیتون محلی و سبزی خوردن تازه", "benefit": "امگا ۳ گیاهی، فیبر محلول بالا و در دسترس با بودجه اقتصادی"},
            {"expensive_or_heavy": "نوشیدنی انرژی‌زا یا شیرینی عصرانه", "smart_swap": "ماست یونانی/ایسلندی + ۱ عدد خرما و دارچین یا چای سبز", "benefit": "جلوگیری از پیک انسولین و افت تمرکز عصرگاهی"},
        ]

        return {
            "micronutrients_today": micro_rounded,
            "micronutrient_targets": micro_targets,
            "food_drug_interactions": interactions,
            "diet_plans_by_goal": diet_targets,
            "smart_persian_swaps": budget_swaps,
        }

    # ---------------- Pillar 5: Smart Bio-Lab OCR/Text Extractor & Clinical Ratios ----------------

    def parse_lab_report_text(self, raw_text: str, test_date: Optional[str] = None) -> dict[str, Any]:
        """
        Extracts biomarkers from pasted lab report text / PDF OCR output, standardizes units
        (e.g. mmol/L -> mg/dL for Glucose/Cholesterol), persists results, and generates doctor questions.
        """
        t_date = test_date or datetime.now(timezone.utc).date().isoformat()
        persian_digits = str.maketrans("۰۱۲۳۴۵۶۷۸۹٫", "0123456789.")
        norm_text = raw_text.translate(persian_digits)
        extracted: list[dict[str, Any]] = []

        for canonical_name, spec in EXTENDED_LAB_CATALOG.items():
            for alias in spec["aliases"]:
                pattern = rf"(?i)(?:^|[\s,;|:/(]){re.escape(alias)}(?:[\s:=)\-]+)([0-9]+(?:\.[0-9]+)?)\s*(mmol/l|mg/dl|ng/ml|pg/ml|u/l|miu/l|g/dl|%)?"
                m = re.search(pattern, norm_text)
                if m:
                    val = float(m.group(1))
                    found_unit = (m.group(2) or "").lower()
                    # Unit standardization: mmol/L -> mg/dL
                    if found_unit == "mmol/l":
                        if "FBS" in canonical_name:
                            val = round(val * 18.018, 1)
                        elif "Cholesterol" in canonical_name or "LDL" in canonical_name or "HDL" in canonical_name:
                            val = round(val * 38.67, 1)
                        elif "Triglycerides" in canonical_name:
                            val = round(val * 88.57, 1)

                    saved = self.base_health.add_lab_result(
                        canonical_name,
                        val,
                        unit=spec["unit"],
                        ref_min=spec["min"],
                        ref_max=spec["max"],
                        test_date=t_date,
                        notes="استخراج هوشمند از متن برگه آزمایش",
                    )
                    extracted.append({**saved, "panel": spec["panel"]})
                    break

        analysis = self.analyze_lab_correlations_and_questions()
        return {
            "extracted_count": len(extracted),
            "extracted_items": extracted,
            "lab_intelligence": analysis,
        }

    def analyze_lab_correlations_and_questions(self) -> dict[str, Any]:
        labs = self.db.query_all("SELECT * FROM health_lab_results ORDER BY test_date DESC, created_at DESC LIMIT 40")
        latest_by_marker: dict[str, dict[str, Any]] = {}
        for lb in labs:
            if lb["biomarker"] not in latest_by_marker:
                latest_by_marker[lb["biomarker"]] = lb

        derived_ratios: list[dict[str, Any]] = []
        doctor_questions: list[str] = []

        tg = latest_by_marker.get("Triglycerides", {}).get("value")
        hdl = latest_by_marker.get("HDL Cholesterol", {}).get("value")
        ldl = latest_by_marker.get("LDL Cholesterol", {}).get("value")
        fbs = latest_by_marker.get("FBS (قند ناشتا)", {}).get("value")
        ins = latest_by_marker.get("Fasting Insulin", {}).get("value")

        if tg and hdl and hdl > 0:
            tg_hdl = round(tg / hdl, 2)
            status = "بهینه (حساسیت انسولینی مطلوب)" if tg_hdl < 2.0 else ("مرزی" if tg_hdl < 3.0 else "افزایش‌یافته — احتمال مقاومت به انسولین")
            derived_ratios.append({"name": "نسبت TG/HDL (شاخص غیرمستقیم مقاومت به انسولین)", "value": tg_hdl, "optimal": "< 2.0", "interpretation": status})
            if tg_hdl >= 2.5:
                doctor_questions.append(f"نسبت تری‌گلیسیرید به HDL من {tg_hdl} است؛ آیا بررسی تکمیلی مقاومت به انسولین و اصلاح کربوهیدرات تصفیه‌شده توصیه می‌کنید؟")

        if ldl and hdl and hdl > 0:
            ldl_hdl = round(ldl / hdl, 2)
            derived_ratios.append({"name": "نسبت آتروژنیک LDL/HDL", "value": ldl_hdl, "optimal": "< 2.5", "interpretation": "مطلوب ✓" if ldl_hdl < 2.5 else "نیازمند توجه قلبی‌عروقی"})

        if fbs and ins:
            homa_ir = round((fbs * ins) / 405.0, 2)
            derived_ratios.append({"name": "شاخص HOMA-IR", "value": homa_ir, "optimal": "< 1.9", "interpretation": "حساسیت انسولینی عالی" if homa_ir < 1.9 else "نیازمند بررسی متابولیک"})

        for marker, row in latest_by_marker.items():
            if row["status"] == "low":
                doctor_questions.append(f"با توجه به پایین‌بودن {marker} ({row['value']} {row['unit']}؛ محدوده مرجع {row['ref_min']}–{row['ref_max']})، چه دوز درمانی و چه بازه زمانی برای تکرار آزمایش مناسب است؟")
            elif row["status"] == "high":
                doctor_questions.append(f"مقدار {marker} ({row['value']} {row['unit']}) بالاتر از محدوده مرجع ({row['ref_max']}) ثبت شده؛ آیا نیاز به بررسی علت زمینه‌ای، اصلاح سبک زندگی یا مداخله دارویی وجود دارد؟")

        if not doctor_questions:
            doctor_questions.append("بر اساس روند فعلی آزمایش‌های من، فاصله زمانی بهینه تا چکاپ بعدی چند ماه است؟")

        return {
            "derived_clinical_ratios": derived_ratios,
            "questions_for_doctor": doctor_questions,
            "catalog_count": len(EXTENDED_LAB_CATALOG),
        }

    # ---------------- Pillar 6 & 7: Sleep, HRV, Mental Health & Cognitive Performance ----------------

    def log_mental_recovery(
        self,
        *,
        iso_date: Optional[str] = None,
        mood_score: int = 7,
        anxiety_level: int = 3,
        burnout_score: int = 3,
        focus_quality: int = 7,
        mental_energy: int = 7,
        hrv_ms: Optional[float] = None,
        sleep_bedtime: str = "23:30",
        sleep_waketime: str = "07:00",
        breathwork_minutes: int = 0,
        notes: str = "",
    ) -> dict[str, Any]:
        d_iso = iso_date or datetime.now(timezone.utc).date().isoformat()
        existing = self.db.query_one("SELECT id FROM health_mental_logs WHERE iso_date = ?", (d_iso,))
        if existing:
            self.db.execute(
                """
                UPDATE health_mental_logs
                SET mood_score=?, anxiety_level=?, burnout_score=?, focus_quality=?, mental_energy=?,
                    hrv_ms=COALESCE(?, hrv_ms), sleep_bedtime=?, sleep_waketime=?,
                    breathwork_minutes=breathwork_minutes + ?, notes=?
                WHERE iso_date=?
                """,
                (int(mood_score), int(anxiety_level), int(burnout_score), int(focus_quality), int(mental_energy), hrv_ms, sleep_bedtime, sleep_waketime, int(breathwork_minutes), notes, d_iso),
            )
            return self.db.query_one("SELECT * FROM health_mental_logs WHERE iso_date = ?", (d_iso,)) or {}
        mid = f"MNT-{uuid.uuid4().hex[:8]}"
        self.db.execute(
            """
            INSERT INTO health_mental_logs
            (id, iso_date, mood_score, anxiety_level, burnout_score, focus_quality, mental_energy, hrv_ms, sleep_bedtime, sleep_waketime, breathwork_minutes, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (mid, d_iso, int(mood_score), int(anxiety_level), int(burnout_score), int(focus_quality), int(mental_energy), hrv_ms, sleep_bedtime, sleep_waketime, int(breathwork_minutes), notes, utc_now_iso()),
        )
        return self.db.query_one("SELECT * FROM health_mental_logs WHERE id = ?", (mid,)) or {}

    def get_mental_and_sleep_analytics(self) -> dict[str, Any]:
        rows = self.db.query_all("SELECT * FROM health_mental_logs ORDER BY iso_date DESC LIMIT 14")
        latest = rows[0] if rows else {
            "mood_score": 7,
            "anxiety_level": 3,
            "burnout_score": 3,
            "focus_quality": 7,
            "mental_energy": 7,
            "hrv_ms": 58.0,
            "sleep_bedtime": "23:30",
            "sleep_waketime": "07:00",
            "breathwork_minutes": 0,
        }
        # Circadian regularity score based on bedtime consistency
        bed_minutes: list[int] = []
        for r in rows[:7]:
            try:
                hh, mm = [int(x) for x in str(r.get("sleep_bedtime", "23:30")).split(":")]
                mins = (hh * 60 + mm) if hh >= 18 else ((hh + 24) * 60 + mm)
                bed_minutes.append(mins)
            except Exception:
                pass
        bed_std = statistics.pstdev(bed_minutes) if len(bed_minutes) > 1 else 15.0
        circadian_regularity = max(40, min(100, int(round(100 - max(0.0, bed_std - 10.0) * 0.8))))

        burnout_risk_pct = min(100, int(round((int(latest["burnout_score"]) * 10 + int(latest["anxiety_level"]) * 6) / 1.6)))
        return {
            "latest": latest,
            "history": list(reversed(rows[:7])),
            "circadian_regularity_score": circadian_regularity,
            "burnout_risk_pct": burnout_risk_pct,
            "cognitive_insight": (
                "ثبات ساعت خواب و HRV فعلی از کار عمیق شناختی پشتیبانی می‌کند."
                if circadian_regularity >= 80 and burnout_risk_pct < 50
                else "نوسان ساعت خواب یا بار استرس روانی بالا است؛ ۲ نوبت تنفس آه فیزیولوژیک و بستن صفحه‌نمایش ۴۵ دقیقه قبل از خواب پیشنهاد می‌شود."
            ),
            "breathwork_protocols": BREATHWORK_PROTOCOLS,
        }

    # ---------------- Pillar 8: Computer Vision Biomechanics & Posture Studio ----------------

    def log_posture_scan(
        self,
        *,
        scan_type: str = "posture_static",
        head_forward_deg: float = 8.0,
        shoulder_symmetry_score: int = 88,
        hip_alignment_score: int = 90,
        notes: str = "",
    ) -> dict[str, Any]:
        findings: list[str] = []
        if head_forward_deg > 12.0:
            findings.append(f"زاویه جلوآمدگی سر ({head_forward_deg}°) کمی بالاتر از وضعیت خنثی است — تمرین Chin Tuck و بالاآوردن نمایشگر تا سطح چشم توصیه می‌شود.")
        elif head_forward_deg > 8.0:
            findings.append(f"جلوآمدگی خفیف سر ({head_forward_deg}°) — استراحت حرکتی هر ۴۵ دقیقه کار پشت میز.")
        else:
            findings.append("راستای سر و گردن در محدوده ارگونومیک مطلوب قرار دارد ✓")

        if shoulder_symmetry_score < 85:
            findings.append("عدم تقارن خفیف شانه‌ها مشاهده شد — بررسی حمل کیف یک‌طرفه و تقویت عضلات ذوزنقه میانی/تحتانی.")
        if hip_alignment_score < 85:
            findings.append("تیلت یا عدم تقارن لگن در نمای حرکتی — کشش خم‌کننده‌های ران (Hip Flexors) و تقویت سرینی میانی.")

        f_penalty = max(0.0, (head_forward_deg - 6.0) * 1.4)
        overall = int(max(45, min(99, round((shoulder_symmetry_score * 0.4 + hip_alignment_score * 0.4 + (100 - f_penalty) * 0.2)))))
        pid = f"POS-{uuid.uuid4().hex[:8]}"
        self.db.execute(
            """
            INSERT INTO health_posture_scans
            (id, recorded_at, scan_type, head_forward_deg, shoulder_symmetry_score, hip_alignment_score, overall_form_score, findings_json, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (pid, utc_now_iso(), scan_type, float(head_forward_deg), int(shoulder_symmetry_score), int(hip_alignment_score), overall, json.dumps(findings, ensure_ascii=False), notes),
        )
        row = self.db.query_one("SELECT * FROM health_posture_scans WHERE id = ?", (pid,)) or {}
        row["findings"] = findings
        return row

    def get_vision_biomechanics_state(self) -> dict[str, Any]:
        rows = self.db.query_all("SELECT * FROM health_posture_scans ORDER BY recorded_at DESC LIMIT 8")
        parsed = []
        for r in rows:
            parsed.append({**r, "findings": json.loads(r.get("findings_json") or "[]")})
        return {
            "disclaimer": "تخمین‌های تصویری و بیومکانیکی صرفاً جهت بازخورد آموزشی و ارگونومیک هستند و معادل اندازه‌گیری قطعی ترکیب بدن (DEXA) یا تشخیص آسیب ارتوپدی نیستند.",
            "latest_scan": parsed[0] if parsed else None,
            "scans_history": parsed,
        }

    # ---------------- Pillar 9: Wearables, IoT & HL7 FHIR R4 Hub ----------------

    def ingest_wearable_stream(
        self,
        *,
        source_device: str,
        protocol: str,
        metrics: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Ingests Apple HealthKit / Android Health Connect / BLE / CGM payloads with full provenance."""
        ingested = 0
        for item in metrics:
            mtype = str(item.get("metric_type", "heart_rate"))
            val = float(item.get("value", 0.0))
            unit = str(item.get("unit", ""))
            measured_at = str(item.get("measured_at") or utc_now_iso())
            self.db.execute(
                """
                INSERT INTO health_wearable_streams (id, measured_at, source_device, protocol, metric_type, value, unit, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (f"WRB-{uuid.uuid4().hex[:8]}", measured_at, source_device, protocol, mtype, val, unit, json.dumps(item.get("meta") or {}, ensure_ascii=False)),
            )
            ingested += 1
            # Auto-propagate into daily/vitals tables
            if mtype in ("steps", "step_count"):
                self.base_health.update_daily_log(steps=int(val))
            elif mtype in ("sleep_hours", "sleep_duration_h"):
                self.base_health.update_daily_log(sleep_hours=round(val, 2))
            elif mtype in ("hrv_sdnn", "hrv_rmssd"):
                self.log_mental_recovery(hrv_ms=val)
            elif mtype in ("resting_heart_rate", "heart_rate"):
                self.base_health.log_vitals(heart_rate_bpm=int(round(val)), notes=f"همگام‌سازی از {source_device}")
            elif mtype in ("cgm_glucose", "blood_glucose"):
                self.base_health.log_vitals(blood_glucose_mg_dl=val, notes=f"سنسور {source_device}")
            elif mtype == "weight":
                self.base_health.log_vitals(weight_kg=val, notes=f"ترازوی هوشمند {source_device}")

        return {"ok": True, "ingested_count": ingested, "source_device": source_device, "protocol": protocol}

    def export_fhir_r4_bundle(self) -> dict[str, Any]:
        """Exports longitudinal patient profile, vitals, labs, conditions & medications as standard HL7 FHIR R4 Bundle."""
        prof = self.base_health._ensure_profile()
        entries: list[dict[str, Any]] = [
            {
                "resource": {
                    "resourceType": "Patient",
                    "id": "icarus-local-patient",
                    "gender": "male" if prof.get("sex") == "male" else "female",
                    "extension": [{"url": "https://icarus.local/privacy", "valueString": "strict-local-only"}],
                }
            }
        ]
        for cond in self.db.query_all("SELECT * FROM health_medical_history WHERE record_type = 'condition' LIMIT 25"):
            entries.append(
                {
                    "resource": {
                        "resourceType": "Condition",
                        "id": cond["id"],
                        "clinicalStatus": {"text": cond["severity_or_status"]},
                        "verificationStatus": {"text": cond["certainty_level"]},
                        "code": {"text": cond["title"]},
                        "recordedDate": cond["created_at"],
                    }
                }
            )
        for med in self.db.query_all("SELECT * FROM health_medications WHERE active = 1"):
            entries.append(
                {
                    "resource": {
                        "resourceType": "MedicationStatement",
                        "id": med["id"],
                        "status": "active",
                        "medicationCodeableConcept": {"text": med["name"]},
                        "dosage": [{"text": f"{med['dosage']} — {med['schedule_label']}"}],
                    }
                }
            )
        for lb in self.db.query_all("SELECT * FROM health_lab_results ORDER BY test_date DESC LIMIT 30"):
            loinc = EXTENDED_LAB_CATALOG.get(lb["biomarker"], {}).get("loinc", "unknown")
            entries.append(
                {
                    "resource": {
                        "resourceType": "Observation",
                        "id": lb["id"],
                        "status": "final",
                        "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/observation-category", "code": "laboratory"}]}],
                        "code": {"coding": [{"system": "http://loinc.org", "code": loinc, "display": lb["biomarker"]}], "text": lb["biomarker"]},
                        "effectiveDateTime": lb["test_date"],
                        "valueQuantity": {"value": lb["value"], "unit": lb["unit"]},
                        "referenceRange": [{"low": {"value": lb["ref_min"]}, "high": {"value": lb["ref_max"]}}],
                    }
                }
            )
        return {
            "resourceType": "Bundle",
            "id": f"icarus-fhir-{uuid.uuid4().hex[:8]}",
            "type": "collection",
            "timestamp": utc_now_iso(),
            "total": len(entries),
            "entry": entries,
        }

    # ---------------- Pillar 10: Scientific Intelligence Search & Evidence Evaluator ----------------

    def query_scientific_evidence(self, query: str = "") -> list[dict[str, Any]]:
        q = query.strip().lower()
        if not q:
            return SCIENTIFIC_EVIDENCE_CARDS
        scored: list[tuple[int, dict[str, Any]]] = []
        for card in SCIENTIFIC_EVIDENCE_CARDS:
            score = 0
            if q in card["topic"].lower() or q in card["recommendation"].lower():
                score += 3
            for kw in card["keywords"]:
                if kw.lower() in q or q in kw.lower():
                    score += 2
            if score > 0:
                scored.append((score, card))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in scored] or SCIENTIFIC_EVIDENCE_CARDS

    # ---------------- Pillar 12: Digital Human Twin & Multi-Scenario What-If Simulator ----------------

    def simulate_digital_twin(
        self,
        *,
        weeks: int = 12,
        daily_calorie_delta_kcal: int = -300,
        protein_g_per_kg: float = 1.8,
        strength_sessions_per_week: int = 4,
        cardio_minutes_per_week: int = 120,
        sleep_hours_per_night: float = 7.5,
        daily_breathwork_minutes: int = 10,
    ) -> dict[str, Any]:
        """
        Computational physiological twin projecting body composition, VO2max, resting HR,
        recovery readiness, and cardiometabolic risk over 4–24 weeks (with explicit validation caveats).
        """
        prof = self.base_health._ensure_profile()
        latest_v = self.db.query_one("SELECT * FROM health_vitals ORDER BY recorded_at DESC LIMIT 1") or {}
        w0 = float(latest_v.get("weight_kg") or prof["weight_kg"])
        h_m = max(1.2, float(prof["height_cm"]) / 100.0)
        age = int(prof["age"])
        sex_male = prof.get("sex") == "male"
        bmi0 = w0 / (h_m * h_m)
        # Deurenberg baseline body-fat estimation
        bf0 = max(8.0, min(45.0, round(1.20 * bmi0 + 0.23 * age - (10.8 if sex_male else 0.0) - 5.4, 1)))
        rhr0 = float(latest_v.get("heart_rate_bpm") or 66.0)
        vo2_0 = round(15.3 * ((208 - 0.7 * age) / max(48.0, rhr0)) * 0.78, 1)

        weeks = max(4, min(24, int(weeks)))
        timeline: list[dict[str, Any]] = []

        curr_w = w0
        fat_mass = w0 * (bf0 / 100.0)
        lean_mass = w0 - fat_mass

        # Physiological partitioning factors
        sleep_recovery_factor = min(1.1, max(0.65, sleep_hours_per_night / 7.5))
        protein_sparing = min(1.0, protein_g_per_kg / 1.8)
        hypertrophy_stimulus_weekly_kg = (
            0.045 * min(1.25, strength_sessions_per_week / 4.0) * protein_sparing * sleep_recovery_factor
            if strength_sessions_per_week >= 2 and daily_calorie_delta_kcal >= -450
            else 0.0
        )

        for wk in range(1, weeks + 1):
            # Dynamic metabolic adaptation dampens calorie delta slightly over time (~2% per week)
            adaptation = math.exp(-0.022 * (wk - 1))
            weekly_kcal_balance = daily_calorie_delta_kcal * 7.0 * adaptation
            if weekly_kcal_balance < 0:
                # Deficit: high protein + strength preserves lean mass
                fat_loss_fraction = min(0.92, 0.68 + 0.14 * protein_sparing + (0.10 if strength_sessions_per_week >= 3 else 0.0))
                fat_delta = (weekly_kcal_balance * fat_loss_fraction) / 7700.0
                lean_delta = (weekly_kcal_balance * (1.0 - fat_loss_fraction)) / 1800.0 + hypertrophy_stimulus_weekly_kg * 0.5
            else:
                lean_gain = hypertrophy_stimulus_weekly_kg + min(0.04, (weekly_kcal_balance * 0.35) / 5500.0)
                fat_delta = max(0.0, (weekly_kcal_balance - lean_gain * 5500.0) / 7700.0)
                lean_delta = lean_gain

            fat_mass = max(4.0, fat_mass + fat_delta)
            lean_mass = max(35.0, lean_mass + lean_delta)
            curr_w = round(fat_mass + lean_mass, 2)
            curr_bf = round((fat_mass / curr_w) * 100.0, 1)

            vo2_gain = (min(240, cardio_minutes_per_week) / 150.0) * 0.22 * wk * sleep_recovery_factor
            curr_vo2 = round(vo2_0 + min(6.5, vo2_gain), 1)
            curr_rhr = round(max(48.0, rhr0 - min(7.0, (cardio_minutes_per_week / 150.0) * 0.35 * wk)), 1)
            readiness_proj = int(max(35, min(98, round(68 + (sleep_hours_per_night - 7.0) * 10 + min(8, daily_breathwork_minutes * 0.5) - max(0, strength_sessions_per_week - 5) * 6))))

            if wk in (1, max(2, weeks // 3), max(3, (2 * weeks) // 3), weeks):
                timeline.append(
                    {
                        "week": wk,
                        "weight_kg": curr_w,
                        "body_fat_pct": curr_bf,
                        "lean_mass_kg": round(lean_mass, 2),
                        "fat_mass_kg": round(fat_mass, 2),
                        "vo2max_est": curr_vo2,
                        "resting_hr_est": curr_rhr,
                        "readiness_est": readiness_proj,
                    }
                )

        final_pt = timeline[-1]
        return {
            "disclaimer": "دوقلوی دیجیتال یک مدل محاسباتی-فیزیولوژیک تخمینی (مبتنی بر معادلات تطبیق متابولیک، پارتیشن انرژی و بار تمرینی) است؛ نه پیش‌بینی قطعی بالینی.",
            "weeks": weeks,
            "baseline": {
                "weight_kg": round(w0, 1),
                "body_fat_pct_est": bf0,
                "lean_mass_kg_est": round(w0 * (1 - bf0 / 100.0), 1),
                "vo2max_est": vo2_0,
                "resting_hr_bpm": rhr0,
            },
            "projected_endpoint": final_pt,
            "net_changes": {
                "weight_delta_kg": round(final_pt["weight_kg"] - w0, 2),
                "fat_mass_delta_kg": round(final_pt["fat_mass_kg"] - (w0 * bf0 / 100.0), 2),
                "lean_mass_delta_kg": round(final_pt["lean_mass_kg"] - (w0 * (1 - bf0 / 100.0)), 2),
                "vo2max_delta": round(final_pt["vo2max_est"] - vo2_0, 1),
            },
            "timeline": timeline,
        }

    # ---------------- Multi-Agent Health AI Orchestrator (8 Specialist Agents) ----------------

    def run_multi_agent_council(self, user_question: str = "") -> dict[str, Any]:
        """
        Coordinates the 8 specialist agents on top of the Unified Health Database and returns
        structured, traceable XAI outputs with clear separation of facts, models, and medical referrals.
        """
        dash = self.base_health.get_base_snapshot()
        baseline = self.compute_personal_baseline()
        safety = self.evaluate_emergency_red_flags(user_question)
        lab_intel = self.analyze_lab_correlations_and_questions()
        trainer = self.get_trainer_analytics(readiness_score=dash["readiness_score"])
        nutrition = self.get_nutrition_intelligence(dash["nutrition_today"]["meals"], dash["medications"], dash["metabolic"], dash["profile"])
        mental = self.get_mental_and_sleep_analytics()
        vision = self.get_vision_biomechanics_state()
        twin = self.simulate_digital_twin(weeks=8)
        evidence = self.query_scientific_evidence(user_question or "خواب پروتئین هوازی")[:2]

        agents_reports = [
            {
                "agent_id": "medical_agent",
                "name": "Medical & Preventive Agent (پزشک پیشگیری و آزمایشگاه)",
                "confidence_pct": 92,
                "epistemic_badge": "مشاهده آزمایشگاهی + قوانین ایمنی",
                "summary": (
                    f"وضعیت اورژانسی: {'هشدار فعال!' if safety['triggers'] else 'بدون علامت خطر حاد ✓'} • "
                    f"فشارخون: {dash['latest_vital'].get('bp_classification', 'نرمال')} • "
                    f"سؤالات آماده برای پزشک: {len(lab_intel['questions_for_doctor'])} مورد."
                ),
                "key_action": lab_intel["questions_for_doctor"][0],
            },
            {
                "agent_id": "fitness_agent",
                "name": "Fitness & Physiology Agent (مربی هوشمند ورزشی)",
                "confidence_pct": 89,
                "epistemic_badge": "مدل بار تمرینی ACWR و 1RM",
                "summary": (
                    f"نسبت بار تمرین ACWR={trainer['acwr']} ({trainer['load_status']}) • "
                    f"حجم هفتگی وزنه: {trainer['weekly_tonnage_kg']} kg • ضریب تطبیق امروز: {int(trainer['adaptive_plan']['volume_multiplier'] * 100)}%."
                ),
                "key_action": trainer["adaptive_plan"]["xai_trace"]["why"],
            },
            {
                "agent_id": "nutrition_agent",
                "name": "Nutrition & Pharmacology Agent (متخصص تغذیه و تداخلات)",
                "confidence_pct": 88,
                "epistemic_badge": "محاسبه متابولیک BMR/TDEE + فارماکوکینتیک غذایی",
                "summary": (
                    f"TDEE={dash['metabolic']['tdee_kcal']} kcal • پروتئین امروز: {dash['nutrition_today']['protein_g']}/{dash['profile']['protein_goal_g']}g • "
                    f"فیبر امروز: {nutrition['micronutrients_today']['fiber_g']}g • بررسی تداخل دارویی: {len(nutrition['food_drug_interactions'])} قاعده فعال."
                ),
                "key_action": (
                    nutrition["food_drug_interactions"][0]["actionable_rule"]
                    if nutrition["food_drug_interactions"]
                    else "توزیع پروتئین در ۳ تا ۴ وعده و دریافت ۳۰ گرم فیبر روزانه را حفظ کنید."
                ),
            },
            {
                "agent_id": "sleep_agent",
                "name": "Sleep & Recovery Agent (متخصص خواب و ریکاوری)",
                "confidence_pct": 90,
                "epistemic_badge": "پایش سری زمانی خواب و HRV",
                "summary": (
                    f"خواب دیشب: {dash['daily_log']['sleep_hours']} ساعت (خط پایه شخصی: {baseline['sleep_hours']['mean']}h) • "
                    f"نظم ساعت زیستی: {mental['circadian_regularity_score']}/100 • HRV: {baseline['hrv_ms']['latest']} ms."
                ),
                "key_action": "ثبیت ساعت خاموشی شبانه در بازه ±۲۰ دقیقه و ۱۰ دقیقه نور خورشید صبحگاهی.",
            },
            {
                "agent_id": "mental_agent",
                "name": "Mental & Cognitive Agent (سلامت روان و شناخت)",
                "confidence_pct": 85,
                "epistemic_badge": "همبستگی روان‌تنی (Somatic-Cognitive)",
                "summary": (
                    f"تمرکز ذهنی: {mental['latest']['focus_quality']}/10 • ریسک فرسودگی: {mental['burnout_risk_pct']}% • "
                    f"تمرین تنفس امروز: {mental['latest']['breathwork_minutes']} دقیقه."
                ),
                "key_action": mental["cognitive_insight"],
            },
            {
                "agent_id": "vision_agent",
                "name": "Vision & Biomechanics Agent (تحلیل پوسچر و حرکت)",
                "confidence_pct": 78,
                "epistemic_badge": "تخمین بیومکانیکی غیرتشخیصی",
                "summary": (
                    f"امتیاز فرم و پوسچر: {vision['latest_scan']['overall_form_score'] if vision['latest_scan'] else 86}/100 • "
                    f"زاویه جلوآمدگی سر: {vision['latest_scan']['head_forward_deg'] if vision['latest_scan'] else 10}°."
                ),
                "key_action": (
                    vision["latest_scan"]["findings"][0]
                    if vision["latest_scan"] and vision["latest_scan"]["findings"]
                    else "هر ۴۵ دقیقه کار پشت سیستم، ۶۰ ثانیه کشش سینه‌ای و Chin Tuck انجام دهید."
                ),
            },
            {
                "agent_id": "research_agent",
                "name": "Scientific Evidence Agent (موتور شواهد علمی)",
                "confidence_pct": 94,
                "epistemic_badge": "سنتز متاآنالیزها و راهنماهای بالینی",
                "summary": f"پشتوانه علمی فعال: «{evidence[0]['topic']}» ({evidence[0]['evidence_strength']}).",
                "key_action": f"{evidence[0]['recommendation']} [منبع: {evidence[0]['references'][0]}]",
            },
            {
                "agent_id": "predictive_agent",
                "name": "Digital Twin & Predictive Agent (دوقلوی دیجیتال و پیش‌بینی)",
                "confidence_pct": 83,
                "epistemic_badge": "مدل شبیه‌سازی ۸ هفته‌ای قابل‌اعتبارسنجی",
                "summary": (
                    f"در صورت تداوم برنامه بهینه طی ۸ هفته: تغییر وزن تخمینی {twin['net_changes']['weight_delta_kg']} kg، "
                    f"تغییر چربی {twin['net_changes']['fat_mass_delta_kg']} kg و ارتقای VO2max به میزان +{twin['net_changes']['vo2max_delta']} واحد."
                ),
                "key_action": f"هشدارهای زودهنگام خط پایه شخصی: {len(baseline['early_warnings'])} مورد.",
            },
        ]

        orchestrator_verdict = (
            f"جمع‌بندی شورای ۸ عامل تخصصی سلامت (امتیاز آمادگی امروز: {dash['readiness_score']}/100): "
            f"{'⚠️ ابتدا هشدار ایمنی پزشکی را بررسی کنید! ' if safety['triggers'] else ''}"
            f"برنامه تمرینی امروز با ضریب بار {int(trainer['adaptive_plan']['volume_multiplier'] * 100)}% تنظیم شد؛ "
            f"تأمین باقی‌مانده پروتئین روزانه ({max(0, round(dash['profile']['protein_goal_g'] - dash['nutrition_today']['protein_g']))} گرم)، "
            f"رعایت فاصله زمانی مکمل‌ها با چای/لبنیات و حفظ نظم خواب شبانه بالاترین بازده جسمی و ذهنی را برای امروز ایجاد می‌کند."
        )

        return {
            "generated_at": utc_now_iso(),
            "question": user_question,
            "orchestrator_verdict": orchestrator_verdict,
            "safety_gate": safety,
            "agents": agents_reports,
            "evidence_highlights": evidence,
        }

    def get_full_intelligence_payload(self) -> dict[str, Any]:
        """Returns the complete 12-pillar Health Intelligence payload for the UI Cockpit."""
        dash = self.base_health.get_base_snapshot()
        baseline = self.compute_personal_baseline()
        safety = self.evaluate_emergency_red_flags()
        trainer = self.get_trainer_analytics(readiness_score=dash["readiness_score"])
        nutrition = self.get_nutrition_intelligence(dash["nutrition_today"]["meals"], dash["medications"], dash["metabolic"], dash["profile"])
        lab_intel = self.analyze_lab_correlations_and_questions()
        mental = self.get_mental_and_sleep_analytics()
        vision = self.get_vision_biomechanics_state()
        wearables = self.db.query_all("SELECT * FROM health_wearable_streams ORDER BY measured_at DESC LIMIT 12")
        twin_default = self.simulate_digital_twin(weeks=12)
        council = self.run_multi_agent_council()
        privacy_mode = self.db.get_setting("health_privacy_mode", {"strict_local_only": True, "anonymize_exports": True, "allow_cloud_research": False})

        return {
            "medical_history": self.list_medical_history(),
            "personal_baseline": baseline,
            "preventive_screenings": self.get_preventive_screenings(dash["profile"]),
            "safety_red_flags": safety,
            "ai_trainer": trainer,
            "ai_nutritionist": nutrition,
            "lab_intelligence": lab_intel,
            "extended_lab_catalog": EXTENDED_LAB_CATALOG,
            "mental_and_sleep": mental,
            "vision_biomechanics": vision,
            "wearable_streams": wearables,
            "scientific_evidence": SCIENTIFIC_EVIDENCE_CARDS,
            "digital_twin_default": twin_default,
            "multi_agent_council": council,
            "privacy_mode": privacy_mode,
        }
