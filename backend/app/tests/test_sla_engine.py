from datetime import UTC, date, datetime, timedelta

from app.services.sla_engine import (
    KST,
    add_sla_minutes,
    calculate_elapsed_sla_minutes,
    compute_sla_status,
)


def _kst(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=KST).astimezone(UTC)


def test_p1_24x7_ignores_weekends_and_hours() -> None:
    # Friday 23:00 KST + 4 hours (240 min) -> Saturday 03:00 KST
    start = _kst(2026, 12, 18, 23, 0)
    due = add_sla_minutes(start, 240, business_hours_only=False)
    assert due.astimezone(KST) == datetime(2026, 12, 19, 3, 0, tzinfo=KST)


def test_business_hours_crosses_weekend_accurately() -> None:
    # Friday 17:30 KST + 8h (480 min) -> 30m on Fri + 450m (7h30m) on Mon -> Mon 16:30 KST
    start = _kst(2026, 12, 18, 17, 30)
    due = add_sla_minutes(start, 480, business_hours_only=True)
    assert due.astimezone(KST) == datetime(2026, 12, 21, 16, 30, tzinfo=KST)


def test_business_hours_skips_public_holidays() -> None:
    # Friday 17:30 KST + 480 min, with Monday Dec 21 as a holiday -> Tuesday Dec 22 16:30 KST
    start = _kst(2026, 12, 18, 17, 30)
    holidays = {date(2026, 12, 21)}
    due = add_sla_minutes(start, 480, business_hours_only=True, holidays=holidays)
    assert due.astimezone(KST) == datetime(2026, 12, 22, 16, 30, tzinfo=KST)


def test_after_hours_and_early_morning_submissions() -> None:
    # Saturday 14:00 KST + 60 min -> Monday 10:00 KST
    sat_due = add_sla_minutes(_kst(2026, 12, 19, 14, 0), 60, business_hours_only=True)
    assert sat_due.astimezone(KST) == datetime(2026, 12, 21, 10, 0, tzinfo=KST)

    # Tuesday 07:30 KST + 120 min -> Tuesday 11:00 KST
    early_due = add_sla_minutes(_kst(2026, 12, 15, 7, 30), 120, business_hours_only=True)
    assert early_due.astimezone(KST) == datetime(2026, 12, 15, 11, 0, tzinfo=KST)


def test_elapsed_business_minutes_across_weekend_and_holiday() -> None:
    # Fri 16:00 KST -> Tue 11:00 KST (Mon is holiday):
    # Fri 16:00~18:00 (120m) + Tue 09:00~11:00 (120m) = 240m
    start = _kst(2026, 12, 18, 16, 0)
    end = _kst(2026, 12, 22, 11, 0)
    elapsed = calculate_elapsed_sla_minutes(
        start, end, business_hours_only=True, holidays={date(2026, 12, 21)}
    )
    assert elapsed == 240


def test_compute_sla_status_variants() -> None:
    now = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)

    st, rem = compute_sla_status(
        ticket_status="IN_PROGRESS",
        sla_resolution_due_at=now + timedelta(minutes=120),
        sla_paused_at=None,
        now_utc=now,
    )
    assert (st, rem) == ("ON_TRACK", 120)

    st, rem = compute_sla_status(
        ticket_status="IN_PROGRESS",
        sla_resolution_due_at=now + timedelta(minutes=45),
        sla_paused_at=None,
        now_utc=now,
    )
    assert (st, rem) == ("WARNING", 45)

    st, rem = compute_sla_status(
        ticket_status="IN_PROGRESS",
        sla_resolution_due_at=now - timedelta(minutes=15),
        sla_paused_at=None,
        now_utc=now,
    )
    assert (st, rem) == ("BREACHED", -15)

    st, rem = compute_sla_status(
        ticket_status="WAITING_FOR_USER",
        sla_resolution_due_at=now + timedelta(minutes=90),
        sla_paused_at=now - timedelta(minutes=10),
        now_utc=now,
    )
    assert (st, rem) == ("PAUSED", 100)

    st, rem = compute_sla_status(
        ticket_status="RESOLVED",
        sla_resolution_due_at=now - timedelta(minutes=100),
        sla_paused_at=None,
        now_utc=now,
    )
    assert (st, rem) == ("COMPLETED", None)
