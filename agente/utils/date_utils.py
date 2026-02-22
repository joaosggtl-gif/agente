"""Week calculation ported from Daily Scale config."""

from __future__ import annotations

from datetime import date, timedelta

WEEK1_START = date(2025, 12, 25)
WEEK1_END = date(2026, 1, 3)
WEEK2_START = date(2026, 1, 4)


def get_custom_week(d: date) -> tuple[int, date, date]:
    """Return (week_number, week_start, week_end) for a given date."""
    if d <= WEEK1_END:
        return 1, WEEK1_START, WEEK1_END
    days_since = (d - WEEK2_START).days
    week_offset = days_since // 7
    week_num = 2 + week_offset
    week_start = WEEK2_START + timedelta(days=week_offset * 7)
    week_end = week_start + timedelta(days=6)
    return week_num, week_start, week_end
