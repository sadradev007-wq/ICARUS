from __future__ import annotations

import csv
import io
import math
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from .config import IcarusSettings, utc_now_iso
from .db import IcarusDB
from .health_intelligence import EXTENDED_LAB_CATALOG, PersonalHumanHealthIntelligenceEngine
from .jalali import describe_date
from .policy import CapabilityPolicyEngine, PolicyTier
from .tasks import UnifiedTaskAndDagEngine

PERSIAN_FOOD_PRESETS: dict[str, dict[str, float]] = {
    "تخم مرغ": {"cal": 155, "pro": 13.0, "carb": 1.1, "fat": 11.0},
    "تخم‌مرغ": {"cal": 155, "pro": 13.0, "carb": 1.1, "fat": 11.0},
    "اوتمیل": {"cal": 310, "pro": 12.0, "carb": 52.0, "fat": 6.0},
    "نان سنگک و پنیر و گردو": {"cal": 360, "pro": 14.0, "carb": 46.0, "fat": 14.0},
    "جوجه کباب": {"cal": 430, "pro": 46.0, "carb": 6.0, "fat": 22.0},
    "جوجه‌کباب با برنج": {"cal": 690, "pro": 51.0, "carb": 68.0, "fat": 23.0},
    "چلوکباب": {"cal": 780, "pro": 44.0, "carb": 72.0, "fat": 34.0},
    "سینه مرغ گریل": {"cal": 280, "pro": 48.0, "carb": 2.0, "fat": 7.5},
    "خورشت قرمه سبزی با برنج": {"cal": 640, "pro": 29.0, "carb": 66.0, "fat": 28.0},
    "خورشت قیمه با برنج": {"cal": 620, "pro": 27.0, "carb": 70.0, "fat": 24.0},
    "سالاد سزار یا فصل": {"cal": 290, "pro": 22.0, "carb": 16.0, "fat": 15.0},
    "ماهی سالمون یا قزل‌آلا": {"cal": 390, "pro": 42.0, "carb": 3.0, "fat": 22.0},
    "شیک پروتئین": {"cal": 180, "pro": 28.0, "carb": 8.0, "fat": 3.0},
    "ماست یونانی و میوه": {"cal": 210, "pro": 16.0, "carb": 24.0, "fat": 4.5},
    "قهوه اسپرسو": {"cal": 10, "pro": 0.5, "carb": 1.5, "fat": 0.2},
}

LAB_REFERENCE_RANGES: dict[str, dict[str, Any]] = {
    "Vitamin D (25-OH)": {"unit": "ng/mL", "min": 30.0, "max": 80.0, "fa": "ویتامین D"},
    "Ferritin": {"unit": "ng/mL", "min": 30.0, "max": 300.0, "fa": "فریتین (ذخیره آهن)"},
    "Vitamin B12": {"unit": "pg/mL", "min": 250.0, "max": 900.0, "fa": "ویتامین B12"},
    "FBS (قند ناشتا)": {"unit": "mg/dL", "min": 70.0, "max": 99.0, "fa": "قند خون ناشتا"},
    "HbA1c": {"unit": "%", "min": 4.0, "max": 5.6, "fa": "قند سه‌ماهه (HbA1c)"},
    "LDL Cholesterol": {"unit": "mg/dL", "min": 40.0, "max": 100.0, "fa": "کلسترول بد (LDL)"},
    "HDL Cholesterol": {"unit": "mg/dL", "min": 45.0, "max": 90.0, "fa": "کلسترول خوب (HDL)"},
    "Triglycerides": {"unit": "mg/dL", "min": 40.0, "max": 150.0, "fa": "تری‌گلیسیرید"},
    "TSH (تیروئید)": {"unit": "mIU/L", "min": 0.45, "max": 4.2, "fa": "هورمون تیروئید (TSH)"},
    "Hemoglobin": {"unit": "g/dL", "min": 13.0, "max": 17.2, "fa": "هموگلوبین خون"},
    **{
        k: {"unit": v["unit"], "min": v["min"], "max": v["max"], "fa": v["fa"], "panel": v["panel"]}
        for k, v in EXTENDED_LAB_CATALOG.items()
    },
}

WORKOUT_METS: dict[str, float] = {
    "strength": 5.5,
    "running": 9.2,
    "walking": 3.8,
    "cycling": 7.0,
    "hiit": 8.8,
    "yoga": 3.0,
    "swimming": 7.5,
}


class HealthAndBioPerformanceEngine:
    """
    Comprehensive Personal Health, Biometrics, Nutrition, Sleep, Medication & Lab Checkup OS.
    Strictly local-only privacy by default; integrates energy readiness directly with ICARUS task coaching.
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
        self._ensure_profile()
        self.intelligence = PersonalHumanHealthIntelligenceEngine(db, settings, policy, tasks, self)

    def _ensure_profile(self) -> dict[str, Any]:
        default_prof = {
            "height_cm": 178.0,
            "weight_kg": 76.5,
            "target_weight_kg": 74.0,
            "age": 30,
            "sex": "male",
            "activity_level": "moderate",
            "water_goal_ml": 2500,
            "steps_goal": 8500,
            "sleep_goal_hours": 7.5,
            "calorie_goal": 2250,
            "protein_goal_g": 140,
        }
        prof = self.db.get_setting("health_profile")
        if not prof:
            self.db.set_setting("health_profile", default_prof)
            return default_prof
        return {**default_prof, **prof}

    def seed_demo_if_empty(self) -> None:
        if self.db.query_one("SELECT id FROM health_vitals LIMIT 1"):
            self.intelligence.seed_extended_demo_if_empty()
            return
        today = datetime.now(timezone.utc).date()
        # Seed 7 days of bio-trends for rich sparklines
        weights = [77.4, 77.2, 77.0, 76.9, 76.8, 76.6, 76.5]
        sleeps = [6.8, 7.2, 7.6, 6.5, 7.8, 8.0, 7.5]
        steps_list = [6400, 8100, 9200, 5800, 8900, 10400, 7200]
        for idx in range(7):
            d_iso = (today - timedelta(days=6 - idx)).isoformat()
            self.db.execute(
                """
                INSERT OR IGNORE INTO health_daily_logs
                (iso_date, sleep_hours, sleep_quality, water_ml, steps, mood_score, energy_score, stress_level, notes, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (d_iso, sleeps[idx], 4, 2000 if idx < 6 else 1500, steps_list[idx], 4, 4, 3, "", utc_now_iso()),
            )
            self.db.execute(
                """
                INSERT INTO health_vitals
                (id, recorded_at, weight_kg, systolic_bp, diastolic_bp, heart_rate_bpm, blood_glucose_mg_dl, spo2_pct, body_temp_c, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"VIT-{uuid.uuid4().hex[:8]}",
                    f"{d_iso}T08:30:00Z",
                    weights[idx],
                    118,
                    76,
                    64 + (idx % 3),
                    89.0,
                    98.0,
                    36.6,
                    "اندازه‌گیری صبحگاهی",
                ),
            )

        today_iso = today.isoformat()
        self.log_meal("breakfast", "تخم‌مرغ و نان سنگک و پنیر و گردو", iso_date=today_iso)
        self.log_meal("lunch", "سینه مرغ گریل و سالاد فصل", calories=490, protein_g=54, carbs_g=22, fat_g=16, iso_date=today_iso)
        self.log_workout("strength", "تمرین مقاومتی بالاتنه و میان‌تنه", duration_minutes=45, intensity="high", iso_date=today_iso)

        self.add_medication("ویتامین D3 (1000 IU)", "۱ کپسول", "ظهر همراه ناهار", stock_remaining=24)
        self.add_medication("منیزیم گلیسینات", "۲۰۰ میلی‌گرم", "شب ۱ ساعت قبل از خواب", stock_remaining=6)
        self.add_medication("امگا ۳ خالص", "۱۰۰۰ میلی‌گرم", "همراه وعده اصلی", stock_remaining=18)

        self.add_lab_result("Vitamin D (25-OH)", 24.5, test_date=today_iso, notes="نیازمند تکمیل دوره مکمل و تکرار آزمایش")
        self.add_lab_result("FBS (قند ناشتا)", 88.0, test_date=today_iso, notes="کاملاً مطلوب")
        self.add_lab_result("LDL Cholesterol", 92.0, test_date=today_iso, notes="در محدوده هدف")
        self.add_lab_result("HDL Cholesterol", 54.0, test_date=today_iso, notes="مطلوب")
        self.add_lab_result("Triglycerides", 104.0, test_date=today_iso, notes="مطلوب")
        self.intelligence.seed_extended_demo_if_empty()

    def update_profile(self, patch: dict[str, Any]) -> dict[str, Any]:
        prof = self._ensure_profile()
        for k, v in patch.items():
            if v is not None and k in prof:
                prof[k] = v
        self.db.set_setting("health_profile", prof)
        return prof

    def _compute_metabolic_metrics(self, prof: dict[str, Any], latest_weight: Optional[float]) -> dict[str, Any]:
        w = float(latest_weight or prof["weight_kg"])
        h_cm = float(prof["height_cm"])
        h_m = max(1.0, h_cm / 100.0)
        age = int(prof["age"])
        bmi = round(w / (h_m * h_m), 1)
        if bmi < 18.5:
            bmi_label = "کمبود وزن"
        elif bmi < 25.0:
            bmi_label = "وزن ایده‌آل و سالم ✓"
        elif bmi < 30.0:
            bmi_label = "اضافه‌وزن خفیف"
        else:
            bmi_label = "نیازمند کاهش وزن هدفمند"

        # Mifflin-St Jeor BMR
        s_offset = 5 if prof.get("sex") == "male" else -161
        bmr = int(round(10 * w + 6.25 * h_cm - 5 * age + s_offset))
        mult_map = {"sedentary": 1.2, "light": 1.375, "moderate": 1.55, "active": 1.725}
        tdee = int(round(bmr * mult_map.get(prof.get("activity_level", "moderate"), 1.55)))
        return {
            "current_weight_kg": w,
            "bmi": bmi,
            "bmi_label": bmi_label,
            "bmr_kcal": bmr,
            "tdee_kcal": tdee,
        }

    @staticmethod
    def classify_blood_pressure(sys_bp: Optional[int], dia_bp: Optional[int]) -> str:
        if not sys_bp or not dia_bp:
            return "ثبت‌نشده"
        if sys_bp >= 140 or dia_bp >= 90:
            return "فشار خون بالا (نیازمند پیگیری پزشکی)"
        if sys_bp >= 130 or dia_bp >= 80:
            return "مرحله ۱ افزایش فشار"
        if sys_bp >= 120 and dia_bp < 80:
            return "مرزی (Elevated)"
        return "نرمال و مطلوب ✓"

    def update_daily_log(
        self,
        *,
        iso_date: Optional[str] = None,
        sleep_hours: Optional[float] = None,
        sleep_quality: Optional[int] = None,
        add_water_ml: int = 0,
        water_ml: Optional[int] = None,
        steps: Optional[int] = None,
        mood_score: Optional[int] = None,
        energy_score: Optional[int] = None,
        stress_level: Optional[int] = None,
        notes: Optional[str] = None,
    ) -> dict[str, Any]:
        d_iso = iso_date or datetime.now(timezone.utc).date().isoformat()
        existing = self.db.query_one("SELECT * FROM health_daily_logs WHERE iso_date = ?", (d_iso,)) or {
            "iso_date": d_iso,
            "sleep_hours": 7.5,
            "sleep_quality": 4,
            "water_ml": 0,
            "steps": 0,
            "mood_score": 4,
            "energy_score": 4,
            "stress_level": 3,
            "notes": "",
        }
        new_water = water_ml if water_ml is not None else max(0, int(existing["water_ml"]) + int(add_water_ml))
        row = {
            "iso_date": d_iso,
            "sleep_hours": float(sleep_hours if sleep_hours is not None else existing["sleep_hours"]),
            "sleep_quality": int(sleep_quality if sleep_quality is not None else existing["sleep_quality"]),
            "water_ml": new_water,
            "steps": int(steps if steps is not None else existing["steps"]),
            "mood_score": int(mood_score if mood_score is not None else existing["mood_score"]),
            "energy_score": int(energy_score if energy_score is not None else existing["energy_score"]),
            "stress_level": int(stress_level if stress_level is not None else existing["stress_level"]),
            "notes": notes if notes is not None else existing["notes"],
            "updated_at": utc_now_iso(),
        }
        self.db.execute(
            """
            INSERT INTO health_daily_logs
            (iso_date, sleep_hours, sleep_quality, water_ml, steps, mood_score, energy_score, stress_level, notes, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(iso_date) DO UPDATE SET
              sleep_hours=excluded.sleep_hours,
              sleep_quality=excluded.sleep_quality,
              water_ml=excluded.water_ml,
              steps=excluded.steps,
              mood_score=excluded.mood_score,
              energy_score=excluded.energy_score,
              stress_level=excluded.stress_level,
              notes=excluded.notes,
              updated_at=excluded.updated_at
            """,
            (
                row["iso_date"],
                row["sleep_hours"],
                row["sleep_quality"],
                row["water_ml"],
                row["steps"],
                row["mood_score"],
                row["energy_score"],
                row["stress_level"],
                row["notes"],
                row["updated_at"],
            ),
        )
        return row

    def log_vitals(
        self,
        *,
        weight_kg: Optional[float] = None,
        systolic_bp: Optional[int] = None,
        diastolic_bp: Optional[int] = None,
        heart_rate_bpm: Optional[int] = None,
        blood_glucose_mg_dl: Optional[float] = None,
        spo2_pct: Optional[float] = None,
        body_temp_c: Optional[float] = None,
        notes: str = "",
    ) -> dict[str, Any]:
        vid = f"VIT-{uuid.uuid4().hex[:8]}"
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO health_vitals
            (id, recorded_at, weight_kg, systolic_bp, diastolic_bp, heart_rate_bpm, blood_glucose_mg_dl, spo2_pct, body_temp_c, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (vid, now, weight_kg, systolic_bp, diastolic_bp, heart_rate_bpm, blood_glucose_mg_dl, spo2_pct, body_temp_c, notes),
        )
        if weight_kg:
            self.update_profile({"weight_kg": weight_kg})
        return self.db.query_one("SELECT * FROM health_vitals WHERE id = ?", (vid,)) or {}

    def log_meal(
        self,
        meal_type: str,
        title: str,
        *,
        calories: Optional[int] = None,
        protein_g: Optional[float] = None,
        carbs_g: Optional[float] = None,
        fat_g: Optional[float] = None,
        iso_date: Optional[str] = None,
    ) -> dict[str, Any]:
        est_cal, est_pro, est_carb, est_fat = 0.0, 0.0, 0.0, 0.0
        for food_name, macros in PERSIAN_FOOD_PRESETS.items():
            if food_name in title:
                est_cal += macros["cal"]
                est_pro += macros["pro"]
                est_carb += macros["carb"]
                est_fat += macros["fat"]
        if est_cal == 0 and calories is None:
            est_cal, est_pro, est_carb, est_fat = 380, 18.0, 42.0, 14.0

        mid = f"MEAL-{uuid.uuid4().hex[:8]}"
        d_iso = iso_date or datetime.now(timezone.utc).date().isoformat()
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO health_meals (id, iso_date, meal_type, title, calories, protein_g, carbs_g, fat_g, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                mid,
                d_iso,
                meal_type,
                title.strip(),
                int(calories if calories is not None else round(est_cal)),
                round(float(protein_g if protein_g is not None else est_pro), 1),
                round(float(carbs_g if carbs_g is not None else est_carb), 1),
                round(float(fat_g if fat_g is not None else est_fat), 1),
                now,
            ),
        )
        return self.db.query_one("SELECT * FROM health_meals WHERE id = ?", (mid,)) or {}

    def log_workout(
        self,
        activity_type: str,
        title: str,
        *,
        duration_minutes: int = 30,
        calories_burned: Optional[int] = None,
        intensity: str = "moderate",
        notes: str = "",
        iso_date: Optional[str] = None,
    ) -> dict[str, Any]:
        prof = self._ensure_profile()
        met = WORKOUT_METS.get(activity_type, 5.0)
        if intensity == "high":
            met *= 1.2
        elif intensity == "low":
            met *= 0.8
        est_burn = int(round(met * float(prof["weight_kg"]) * (duration_minutes / 60.0)))
        wid = f"WRK-{uuid.uuid4().hex[:8]}"
        d_iso = iso_date or datetime.now(timezone.utc).date().isoformat()
        self.db.execute(
            """
            INSERT INTO health_workouts
            (id, iso_date, activity_type, title, duration_minutes, calories_burned, intensity, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                wid,
                d_iso,
                activity_type,
                title.strip(),
                int(duration_minutes),
                int(calories_burned if calories_burned is not None else est_burn),
                intensity,
                notes,
                utc_now_iso(),
            ),
        )
        return self.db.query_one("SELECT * FROM health_workouts WHERE id = ?", (wid,)) or {}

    def add_medication(self, name: str, dosage: str, schedule_label: str, stock_remaining: int = 30) -> dict[str, Any]:
        mid = f"MED-{uuid.uuid4().hex[:8]}"
        self.db.execute(
            """
            INSERT INTO health_medications (id, name, dosage, schedule_label, stock_remaining, active, created_at)
            VALUES (?, ?, ?, ?, ?, 1, ?)
            """,
            (mid, name.strip(), dosage.strip(), schedule_label.strip(), int(stock_remaining), utc_now_iso()),
        )
        return self.db.query_one("SELECT * FROM health_medications WHERE id = ?", (mid,)) or {}

    def take_medication(self, med_id: str) -> dict[str, Any]:
        med = self.db.query_one("SELECT * FROM health_medications WHERE id = ?", (med_id,))
        if not med:
            raise KeyError(f"Medication not found: {med_id}")
        today_iso = datetime.now(timezone.utc).date().isoformat()
        next_stock = max(0, int(med["stock_remaining"]) - 1)
        self.db.execute(
            "UPDATE health_medications SET last_taken_date = ?, stock_remaining = ? WHERE id = ?",
            (today_iso, next_stock, med_id),
        )
        return self.db.query_one("SELECT * FROM health_medications WHERE id = ?", (med_id,)) or {}

    def add_lab_result(
        self,
        biomarker: str,
        value: float,
        *,
        unit: Optional[str] = None,
        ref_min: Optional[float] = None,
        ref_max: Optional[float] = None,
        test_date: Optional[str] = None,
        notes: str = "",
    ) -> dict[str, Any]:
        preset = LAB_REFERENCE_RANGES.get(biomarker, {"unit": unit or "unit", "min": 0.0, "max": 100.0})
        r_min = float(ref_min if ref_min is not None else preset["min"])
        r_max = float(ref_max if ref_max is not None else preset["max"])
        u_str = unit or preset["unit"]
        if value < r_min:
            status = "low"
        elif value > r_max:
            status = "high"
        else:
            status = "normal"

        lid = f"LAB-{uuid.uuid4().hex[:8]}"
        t_date = test_date or datetime.now(timezone.utc).date().isoformat()
        self.db.execute(
            """
            INSERT INTO health_lab_results
            (id, test_date, biomarker, value, unit, ref_min, ref_max, status, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (lid, t_date, biomarker, float(value), u_str, r_min, r_max, status, notes, utc_now_iso()),
        )
        return self.db.query_one("SELECT * FROM health_lab_results WHERE id = ?", (lid,)) or {}

    def create_followup_task_from_health(self, title: str, rationale: str) -> dict[str, Any]:
        return self.tasks.create_task(
            title,
            description=rationale,
            priority="high",
            status="next",
            local_only=True,
            source="health_coach",
            tags=["سلامت", "پیگیری پزشکی"],
        )

    def get_base_snapshot(self) -> dict[str, Any]:
        prof = self._ensure_profile()
        today = datetime.now(timezone.utc).date()
        today_iso = today.isoformat()
        daily = self.db.query_one("SELECT * FROM health_daily_logs WHERE iso_date = ?", (today_iso,)) or self.update_daily_log(iso_date=today_iso)

        vitals = self.db.query_all("SELECT * FROM health_vitals ORDER BY recorded_at DESC LIMIT 14")
        latest_vital = vitals[0] if vitals else None
        metabolic = self._compute_metabolic_metrics(prof, latest_vital["weight_kg"] if latest_vital else None)

        meals_today = self.db.query_all("SELECT * FROM health_meals WHERE iso_date = ? ORDER BY created_at DESC", (today_iso,))
        workouts_week = self.db.query_all(
            "SELECT * FROM health_workouts WHERE iso_date >= ? ORDER BY iso_date DESC, created_at DESC",
            ((today - timedelta(days=6)).isoformat(),),
        )
        meds = self.db.query_all("SELECT * FROM health_medications WHERE active = 1 ORDER BY created_at ASC")
        labs = self.db.query_all("SELECT * FROM health_lab_results ORDER BY test_date DESC, created_at DESC LIMIT 15")
        history_logs = self.db.query_all("SELECT * FROM health_daily_logs ORDER BY iso_date DESC LIMIT 10")

        # Nutrition sums today
        cal_in = sum(m["calories"] for m in meals_today)
        pro_in = round(sum(m["protein_g"] for m in meals_today), 1)
        carb_in = round(sum(m["carbs_g"] for m in meals_today), 1)
        fat_in = round(sum(m["fat_g"] for m in meals_today), 1)
        cal_burned_today = sum(w["calories_burned"] for w in workouts_week if w["iso_date"] == today_iso)
        weekly_active_minutes = sum(w["duration_minutes"] for w in workouts_week)

        # Bio-Readiness & Energy Score (0 - 100)
        sleep_ratio = min(1.0, float(daily["sleep_hours"]) / max(6.0, float(prof["sleep_goal_hours"])))
        water_ratio = min(1.0, float(daily["water_ml"]) / max(1000.0, float(prof["water_goal_ml"])))
        steps_ratio = min(1.0, float(daily["steps"]) / max(3000.0, float(prof["steps_goal"])))
        stress_penalty = max(0, (int(daily["stress_level"]) - 4) * 4)
        readiness_score = int(
            max(
                20,
                min(
                    100,
                    round(sleep_ratio * 38 + (int(daily["sleep_quality"]) / 5.0) * 18 + water_ratio * 18 + steps_ratio * 16 + 10 - stress_penalty),
                ),
            )
        )

        # Proactive Strategic Health Alerts & Recommendations
        alerts: list[dict[str, str]] = []
        if float(daily["sleep_hours"]) < 6.5:
            alerts.append(
                {
                    "severity": "warning",
                    "title": "کسری خواب و کاهش ظرفیت شناختی",
                    "advice": f"خواب ثبت‌شده ({daily['sleep_hours']} ساعت) کمتر از حد بهینه است؛ امروز کارهای معماری سنگین را به صبح محدود کنید و از تصمیم‌های پرریسک شبانه بپرهیزید.",
                }
            )
        if int(daily["water_ml"]) < int(prof["water_goal_ml"] * 0.6):
            alerts.append(
                {
                    "severity": "info",
                    "title": "کم‌آبی خفیف روزانه",
                    "advice": f"تا الان {daily['water_ml']} از {prof['water_goal_ml']} میلی‌لیتر آب مصرف شده؛ همین الان یک لیوان آب بنوشید تا تمرکز ذهنی افت نکند.",
                }
            )
        for m in meds:
            if int(m["stock_remaining"]) <= 7:
                alerts.append(
                    {
                        "severity": "warning",
                        "title": f"موجودی کم مکمل/دارو: {m['name']}",
                        "advice": f"فقط {m['stock_remaining']} عدد باقی مانده است؛ سفارش تمدید را در لیست کارها ثبت کنید.",
                    }
                )
        for lb in labs:
            if lb["status"] != "normal":
                dir_fa = "پایین‌تر از حد نرمال" if lb["status"] == "low" else "بالاتر از حد نرمال"
                alerts.append(
                    {
                        "severity": "critical",
                        "title": f"شاخص آزمایشگاهی خارج از محدوده: {lb['biomarker']}",
                        "advice": f"مقدار {lb['value']} {lb['unit']} ({dir_fa}: بازه {lb['ref_min']} تا {lb['ref_max']}) — پیگیری با پزشک متخصص توصیه می‌شود.",
                    }
                )

        return {
            "today_jalali": describe_date(today).jalali_persian_digits,
            "profile": prof,
            "metabolic": metabolic,
            "readiness_score": readiness_score,
            "daily_log": daily,
            "nutrition_today": {
                "calories_in": cal_in,
                "calorie_goal": prof["calorie_goal"],
                "calories_burned_workout": cal_burned_today,
                "net_calories": cal_in - cal_burned_today,
                "protein_g": pro_in,
                "protein_goal_g": prof["protein_goal_g"],
                "carbs_g": carb_in,
                "fat_g": fat_in,
                "meals": meals_today,
            },
            "fitness": {
                "weekly_active_minutes": weekly_active_minutes,
                "who_target_minutes": 150,
                "workouts": workouts_week,
            },
            "latest_vital": {
                **(latest_vital or {}),
                "bp_classification": self.classify_blood_pressure(
                    latest_vital.get("systolic_bp") if latest_vital else None,
                    latest_vital.get("diastolic_bp") if latest_vital else None,
                ),
            },
            "vitals_history": list(reversed(vitals)),
            "daily_history": list(reversed(history_logs)),
            "medications": [
                {**m, "taken_today": m.get("last_taken_date") == today_iso}
                for m in meds
            ],
            "lab_results": labs,
            "lab_reference_catalog": LAB_REFERENCE_RANGES,
            "food_presets": list(PERSIAN_FOOD_PRESETS.keys()),
            "habits": self.get_habits_state(),
            "fasting": self.get_fasting_state(),
            "coach_alerts": alerts,
        }

    def get_dashboard(self) -> dict[str, Any]:
        base = self.get_base_snapshot()
        base["intelligence"] = self.intelligence.get_full_intelligence_payload()
        return base

    # ---------------- Bio-Habits Streak & Intermittent Fasting ----------------

    def get_habits_state(self) -> list[dict[str, Any]]:
        today_iso = datetime.now(timezone.utc).date().isoformat()
        default_habits = [
            {"id": "no-sugar", "title": "بدون قند مصنوعی و نوشابه", "streak": 5, "last_done_date": None},
            {"id": "morning-sun", "title": "۱۰ دقیقه نور طبیعی صبحگاهی", "streak": 8, "last_done_date": None},
            {"id": "breathwork", "title": "تنفس عمیق / مدیتیشن کاهش کورتیزول", "streak": 4, "last_done_date": None},
            {"id": "posture-walk", "title": "کشش ستون فقرات و پیاده‌روی بین کدنویسی", "streak": 6, "last_done_date": None},
        ]
        habits = self.db.get_setting("health_habits", default_habits)
        return [{**h, "done_today": h.get("last_done_date") == today_iso} for h in habits]

    def toggle_habit(self, habit_id: str) -> list[dict[str, Any]]:
        today_iso = datetime.now(timezone.utc).date().isoformat()
        habits = self.get_habits_state()
        updated = []
        for h in habits:
            item = {k: v for k, v in h.items() if k != "done_today"}
            if item["id"] == habit_id:
                if item.get("last_done_date") == today_iso:
                    item["last_done_date"] = None
                    item["streak"] = max(0, int(item.get("streak", 1)) - 1)
                else:
                    item["last_done_date"] = today_iso
                    item["streak"] = int(item.get("streak", 0)) + 1
            updated.append(item)
        self.db.set_setting("health_habits", updated)
        return self.get_habits_state()

    def get_fasting_state(self) -> dict[str, Any]:
        default_fast = {
            "protocol": "16:8",
            "target_hours": 16,
            "active": False,
            "started_at": None,
        }
        st = {**default_fast, **(self.db.get_setting("health_fasting") or {})}
        elapsed_hours = 0.0
        if st["active"] and st.get("started_at"):
            try:
                dt_start = datetime.fromisoformat(str(st["started_at"]).replace("Z", "+00:00"))
                elapsed_hours = round(max(0.0, (datetime.now(timezone.utc) - dt_start).total_seconds() / 3600.0), 1)
            except Exception:
                elapsed_hours = 0.0
        st["elapsed_hours"] = elapsed_hours
        st["progress_pct"] = min(100, round((elapsed_hours / max(1, st["target_hours"])) * 100))
        return st

    def update_fasting(self, protocol: str = "16:8", action: str = "start") -> dict[str, Any]:
        target_map = {"14:10": 14, "16:8": 16, "18:6": 18, "20:4": 20}
        target_hours = target_map.get(protocol, 16)
        if action == "stop":
            state = {"protocol": protocol, "target_hours": target_hours, "active": False, "started_at": None}
        else:
            state = {"protocol": protocol, "target_hours": target_hours, "active": True, "started_at": utc_now_iso()}
        self.db.set_setting("health_fasting", state)
        return self.get_fasting_state()

    def export_health_csv(self) -> str:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["record_type", "date", "metric_or_item", "value", "secondary_or_unit", "status_or_notes"])
        for d in self.db.query_all("SELECT * FROM health_daily_logs ORDER BY iso_date DESC LIMIT 90"):
            writer.writerow(["daily_log", d["iso_date"], "sleep_hours", d["sleep_hours"], f"water={d['water_ml']}ml", f"steps={d['steps']}"])
        for v in self.db.query_all("SELECT * FROM health_vitals ORDER BY recorded_at DESC LIMIT 90"):
            writer.writerow(["vital", v["recorded_at"], "weight_bp_hr", v["weight_kg"], f"{v['systolic_bp']}/{v['diastolic_bp']} mmHg", f"HR={v['heart_rate_bpm']}"])
        for lb in self.db.query_all("SELECT * FROM health_lab_results ORDER BY test_date DESC LIMIT 90"):
            writer.writerow(["lab", lb["test_date"], lb["biomarker"], lb["value"], lb["unit"], lb["status"]])
        return buf.getvalue()
