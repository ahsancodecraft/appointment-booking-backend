from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True)
class TimeSlot:
    """Immutable UTC-normalized half-open interval [start, end)."""

    start: datetime
    end: datetime

    def __init__(self, start_time: datetime, duration_minutes: int) -> None:
        if not isinstance(start_time, datetime) or start_time.tzinfo is None:
            raise ValueError("Start time must be timezone-aware (UTC)")
        if isinstance(duration_minutes, bool) or duration_minutes <= 0:
            raise ValueError("Duration must be a positive integer in minutes")

        normalized_start = start_time.astimezone(timezone.utc)
        normalized_end = normalized_start + timedelta(minutes=duration_minutes)

        object.__setattr__(self, "start", normalized_start)
        object.__setattr__(self, "end", normalized_end)

    @property
    def duration_minutes(self) -> int:
        return int((self.end - self.start).total_seconds() // 60)

    def overlaps_with(self, other: TimeSlot) -> bool:
        """Return True iff [start, end) intersects [other.start, other.end)."""
        return self.start < other.end and self.end > other.start

    def fits_within(self, window_start: datetime, window_end: datetime) -> bool:
        """Return True iff this slot falls completely inside a UTC availability window."""
        if window_start.tzinfo is None or window_end.tzinfo is None:
            raise ValueError("Availability window bounds must be timezone-aware (UTC)")
        start_utc = window_start.astimezone(timezone.utc)
        end_utc = window_end.astimezone(timezone.utc)
        if end_utc <= start_utc:
            raise ValueError("Availability window end must be after start")
        return self.start >= start_utc and self.end <= end_utc
