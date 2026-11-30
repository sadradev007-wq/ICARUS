from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Optional

PERSIAN_MONTHS = [
    "فروردین",
    "اردیبهشت",
    "خرداد",
    "تیر",
    "مرداد",
    "شهریور",
    "مهر",
    "آبان",
    "آذر",
    "دی",
    "بهمن",
    "اسفند",
]

# Week starting Saturday (index 0 = شنبه ... index 6 = جمعه)
PERSIAN_WEEKDAYS_SAT_FIRST = [
    "شنبه",
    "یکشنبه",
    "دوشنبه",
    "سه‌شنبه",
    "چهارشنبه",
    "پنجشنبه",
    "جمعه",
]

PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
ASCII_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def to_persian_digits(val: str | int) -> str:
    return str(val).translate(PERSIAN_DIGITS)


def to_ascii_digits(val: str) -> str:
    return val.translate(ASCII_DIGITS)


def gregorian_to_jalali(gy: int, gm: int, gd: int) -> tuple[int, int, int]:
    """Exact Gregorian to Jalali (Solar Hijri) conversion."""
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = (
        355666
        + (365 * gy)
        + ((gy2 + 3) // 4)
        - ((gy2 + 99) // 100)
        + ((gy2 + 399) // 400)
        + gd
        + g_d_m[gm - 1]
    )
    jy = -1595 + (33 * (days // 12053))
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm = 1 + (days // 31)
        jd = 1 + (days % 31)
    else:
        jm = 7 + ((days - 186) // 30)
        jd = 1 + ((days - 186) % 30)
    return jy, jm, jd


def jalali_to_gregorian(jy: int, jm: int, jd: int) -> tuple[int, int, int]:
    """Exact Jalali (Solar Hijri) to Gregorian conversion."""
    jy += 1595
    days = -355668 + (365 * jy) + ((jy // 33) * 8) + (((jy % 33) + 3) // 4) + jd
    if jm < 7:
        days += (jm - 1) * 31
    else:
        days += ((jm - 7) * 30) + 186
    gy = 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        days -= 1
        gy += 100 * (days // 36524)
        days %= 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    gd = days + 1
    sal_a = [
        0,
        31,
        29 if ((gy % 4 == 0 and gy % 100 != 0) or (gy % 400 == 0)) else 28,
        31,
        30,
        31,
        30,
        31,
        31,
        30,
        31,
        30,
        31,
    ]
    gm = 0
    while gm < 13 and gd > sal_a[gm]:
        gd -= sal_a[gm]
        gm += 1
    return gy, gm, gd


def is_jalali_leap(jy: int) -> bool:
    _, gm, gd = jalali_to_gregorian(jy, 12, 30)
    jy_check, jm_check, jd_check = gregorian_to_jalali(*jalali_to_gregorian(jy, 12, 30))
    return (jy_check, jm_check, jd_check) == (jy, 12, 30)


def jalali_month_days(jy: int, jm: int) -> int:
    if 1 <= jm <= 6:
        return 31
    if 7 <= jm <= 11:
        return 30
    return 30 if is_jalali_leap(jy) else 29


def sat_first_weekday(d: date) -> int:
    """Convert Python weekday (Mon=0..Sun=6) to Saturday-first (Sat=0..Fri=6)."""
    return (d.weekday() + 2) % 7


JALALI_OCCASIONS = {
    (1, 1): ("عید نوروز", True),
    (1, 2): ("عید نوروز", True),
    (1, 3): ("عید نوروز", True),
    (1, 4): ("عید نوروز", True),
    (1, 13): ("روز طبیعت (سیزده‌به‌در)", True),
    (2, 1): ("روز بزرگداشت سعدی", False),
    (2, 25): ("روز بزرگداشت فردوسی", False),
    (7, 20): ("روز بزرگداشت حافظ", False),
    (9, 30): ("شب یلدا", False),
    (12, 5): ("روز مهندس (بزرگداشت خواجه نصیرالدین طوسی)", False),
    (12, 29): ("روز ملی شدن صنعت نفت", True),
}


@dataclass
class DualDateInfo:
    iso_date: str
    jy: int
    jm: int
    jd: int
    jm_name: str
    weekday_index: int
    weekday_fa: str
    jalali_formatted: str
    jalali_persian_digits: str
    occasion: Optional[str] = None
    is_holiday: bool = False

    def to_dict(self) -> dict:
        return {
            "iso_date": self.iso_date,
            "jy": self.jy,
            "jm": self.jm,
            "jd": self.jd,
            "jm_name": self.jm_name,
            "weekday_index": self.weekday_index,
            "weekday_fa": self.weekday_fa,
            "jalali_formatted": self.jalali_formatted,
            "jalali_persian_digits": self.jalali_persian_digits,
            "occasion": self.occasion,
            "is_holiday": self.is_holiday,
        }


def describe_date(d: date) -> DualDateInfo:
    jy, jm, jd = gregorian_to_jalali(d.year, d.month, d.day)
    w_idx = sat_first_weekday(d)
    occ, holiday = JALALI_OCCASIONS.get((jm, jd), (None, False))
    if w_idx == 6:  # جمعه
        holiday = True
    jm_name = PERSIAN_MONTHS[jm - 1]
    j_fmt = f"{jy:04d}/{jm:02d}/{jd:02d}"
    j_fa = f"{PERSIAN_WEEKDAYS_SAT_FIRST[w_idx]} {to_persian_digits(jd)} {jm_name} {to_persian_digits(jy)}"
    return DualDateInfo(
        iso_date=d.isoformat(),
        jy=jy,
        jm=jm,
        jd=jd,
        jm_name=jm_name,
        weekday_index=w_idx,
        weekday_fa=PERSIAN_WEEKDAYS_SAT_FIRST[w_idx],
        jalali_formatted=j_fmt,
        jalali_persian_digits=j_fa,
        occasion=occ,
        is_holiday=holiday,
    )


def build_jalali_month_grid(jy: int, jm: int) -> dict:
    total_days = jalali_month_days(jy, jm)
    gy1, gm1, gd1 = jalali_to_gregorian(jy, jm, 1)
    first_date = date(gy1, gm1, gd1)
    start_offset = sat_first_weekday(first_date)
    days = []
    for day_num in range(1, total_days + 1):
        gy, gm, gd = jalali_to_gregorian(jy, jm, day_num)
        days.append(describe_date(date(gy, gm, gd)).to_dict())
    return {
        "jy": jy,
        "jm": jm,
        "jm_name": PERSIAN_MONTHS[jm - 1],
        "title_fa": f"{PERSIAN_MONTHS[jm - 1]} {to_persian_digits(jy)}",
        "start_weekday_sat_index": start_offset,
        "total_days": total_days,
        "days": days,
    }


def parse_persian_natural_date(text: str, reference: Optional[date] = None) -> Optional[date]:
    """Parse conversational Persian or Jalali dates into a Python Gregorian date."""
    ref = reference or datetime.now(timezone.utc).date()
    norm = to_ascii_digits(text.strip())

    # Explicit Jalali YYYY/MM/DD (e.g. 1405/09/15)
    m_jalali = re.search(r"\b(13\d{2}|14\d{2})[/-](\d{1,2})[/-](\d{1,2})\b", norm)
    if m_jalali:
        jy, jm, jd = int(m_jalali.group(1)), int(m_jalali.group(2)), int(m_jalali.group(3))
        if 1 <= jm <= 12 and 1 <= jd <= 31:
            gy, gm, gd = jalali_to_gregorian(jy, jm, jd)
            return date(gy, gm, gd)

    # Explicit Gregorian YYYY-MM-DD
    m_greg = re.search(r"\b(20\d{2})-(\d{2})-(\d{2})\b", norm)
    if m_greg:
        return date(int(m_greg.group(1)), int(m_greg.group(2)), int(m_greg.group(3)))

    if "پس‌فردا" in norm or "پس فردا" in norm:
        return ref + timedelta(days=2)
    if "فردا" in norm:
        return ref + timedelta(days=1)
    if "امروز" in norm:
        return ref
    if "هفته آینده" in norm or "هفته بعد" in norm:
        return ref + timedelta(days=7)

    m_days = re.search(r"(\d+)\s*روز\s*(?:دیگر|بعد|آینده)", norm)
    if m_days:
        return ref + timedelta(days=int(m_days.group(1)))

    for idx, w_name in enumerate(PERSIAN_WEEKDAYS_SAT_FIRST):
        plain = w_name.replace("\u200c", " ")
        if w_name in norm or plain in norm:
            cur_idx = sat_first_weekday(ref)
            delta = (idx - cur_idx) % 7
            if delta == 0:
                delta = 7
            return ref + timedelta(days=delta)

    return None
