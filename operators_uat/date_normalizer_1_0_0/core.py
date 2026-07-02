# -*- coding: utf-8 -*-

import calendar
from datetime import datetime
from typing import List, Optional


def _last_month_end(today: Optional[datetime] = None) -> str:
    """Return last month end in YYYYMMDD.

    Args:
        today: Optional current date for testing.

    Returns:
        Last month end date string.
    """
    now = today or datetime.now()
    first_day_current_month = datetime(now.year, now.month, 1)
    if first_day_current_month.month == 1:
        year = first_day_current_month.year - 1
        month = 12
    else:
        year = first_day_current_month.year
        month = first_day_current_month.month - 1
    day = calendar.monthrange(year, month)[1]
    return f"{year:04d}{month:02d}{day:02d}"


def _normalize_single_date(raw: str) -> str:
    """Normalize one YYYYMMDD date string.

    Rules:
        - Non-8-digit input returns empty string.
        - Invalid month returns empty string.
        - Day overflow is clamped to month end.

    Args:
        raw: Raw date token.

    Returns:
        Normalized date or empty string when invalid.
    """
    value = (raw or "").strip()
    if len(value) != 8 or not value.isdigit():
        return ""

    year = int(value[:4])
    month = int(value[4:6])
    day = int(value[6:8])

    if month < 1 or month > 12:
        return ""

    max_day = calendar.monthrange(year, month)[1]
    if day < 1:
        return ""
    day = min(day, max_day)
    return f"{year:04d}{month:02d}{day:02d}"


def normalize_dates(dates: str, fallback_mode: str = "last_month_end", fallback_date: str = "") -> str:
    """Normalize comma-separated date string.

    Args:
        dates: Comma-separated date values in YYYYMMDD.
        fallback_mode: Fallback policy, one of `last_month_end` or `fixed_date`.
        fallback_date: Used when fallback_mode is `fixed_date`.

    Returns:
        Comma-separated normalized dates.
    """
    normalized: List[str] = []
    for token in (dates or "").split(","):
        fixed = _normalize_single_date(token)
        if fixed:
            normalized.append(fixed)

    if normalized:
        return ",".join(normalized)

    if fallback_mode == "fixed_date":
        fixed = _normalize_single_date(fallback_date)
        if fixed:
            return fixed

    return _last_month_end()
