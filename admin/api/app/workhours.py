"""Working-hours arithmetic for reply and response targets.

Default schedule: Mon–Fri 10:00–19:00 Asia/Yerevan (open question 2 in the spec). It is stored in the
`working_hours` app setting and can be changed by the Owner.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from .models import AppSetting

DEFAULT_WORKING_HOURS = {"timezone": "Asia/Yerevan", "days": [0, 1, 2, 3, 4], "start": "10:00", "end": "19:00"}


@dataclass(frozen=True)
class Schedule:
    tz: ZoneInfo
    days: frozenset[int]  # Monday = 0
    start: time
    end: time

    @classmethod
    def from_dict(cls, raw: dict) -> "Schedule":
        return cls(
            tz=ZoneInfo(raw["timezone"]),
            days=frozenset(int(d) for d in raw["days"]),
            start=time.fromisoformat(raw["start"]),
            end=time.fromisoformat(raw["end"]),
        )


def load_schedule(db: Session) -> Schedule:
    row = db.get(AppSetting, "working_hours")
    return Schedule.from_dict(row.value if row and isinstance(row.value, dict) else DEFAULT_WORKING_HOURS)


def working_seconds_between(start: datetime, end: datetime, schedule: Schedule) -> float:
    """Seconds of working time in [start, end)."""
    if end <= start or not schedule.days or schedule.end <= schedule.start:
        return 0.0
    local_start = start.astimezone(schedule.tz)
    local_end = end.astimezone(schedule.tz)
    total = 0.0
    day = local_start.date()
    while day <= local_end.date():
        if day.weekday() in schedule.days:
            win_start = datetime.combine(day, schedule.start, tzinfo=schedule.tz)
            win_end = datetime.combine(day, schedule.end, tzinfo=schedule.tz)
            lo = max(win_start, local_start)
            hi = min(win_end, local_end)
            if hi > lo:
                total += (hi - lo).total_seconds()
        day += timedelta(days=1)
    return total


def working_hours_since(start: datetime, schedule: Schedule, now: datetime | None = None) -> float:
    return working_seconds_between(start, now or datetime.now(UTC), schedule) / 3600
