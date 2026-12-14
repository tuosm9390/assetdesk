from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
WORK_START = time(9, 0)
WORK_END = time(18, 0)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _is_business_day(d: date, holidays: set[date]) -> bool:
    return d.weekday() < 5 and d not in holidays


def _next_business_morning(d: date, holidays: set[date]) -> datetime:
    cur = d + timedelta(days=1)
    while not _is_business_day(cur, holidays):
        cur += timedelta(days=1)
    return datetime.combine(cur, WORK_START, tzinfo=KST)


def _snap_to_business_window(dt_kst: datetime, holidays: set[date]) -> datetime:
    cur = dt_kst
    if not _is_business_day(cur.date(), holidays):
        return _next_business_morning(cur.date(), holidays)
    if cur.time() < WORK_START:
        return datetime.combine(cur.date(), WORK_START, tzinfo=KST)
    if cur.time() >= WORK_END:
        return _next_business_morning(cur.date(), holidays)
    return cur


def add_sla_minutes(
    start_utc: datetime,
    minutes: int,
    *,
    business_hours_only: bool,
    holidays: set[date] | None = None,
) -> datetime:
    """시작 시각(UTC)에 SLA 분(minutes)을 가산한 목표 마감 시각(UTC)을 계산합니다."""
    start = _ensure_utc(start_utc)
    if minutes <= 0:
        return start
    if not business_hours_only:
        return start + timedelta(minutes=minutes)

    holiday_set = holidays or set()
    cursor = _snap_to_business_window(start.astimezone(KST), holiday_set)
    remaining_seconds = float(minutes * 60)

    while remaining_seconds > 0:
        cursor = _snap_to_business_window(cursor, holiday_set)
        day_end = datetime.combine(cursor.date(), WORK_END, tzinfo=KST)
        available_seconds = (day_end - cursor).total_seconds()

        if remaining_seconds <= available_seconds:
            cursor = cursor + timedelta(seconds=remaining_seconds)
            remaining_seconds = 0.0
        else:
            remaining_seconds -= available_seconds
            cursor = _next_business_morning(cursor.date(), holiday_set)

    return cursor.astimezone(UTC)


def calculate_elapsed_sla_minutes(
    start_utc: datetime,
    end_utc: datetime,
    *,
    business_hours_only: bool,
    holidays: set[date] | None = None,
) -> int:
    """두 시각 사이의 경과 SLA 시간(분)을 계산합니다. WAITING_FOR_USER 일시정지 연장 산정에 사용합니다."""
    start = _ensure_utc(start_utc)
    end = _ensure_utc(end_utc)
    if end <= start:
        return 0
    if not business_hours_only:
        return int((end - start).total_seconds() // 60)

    holiday_set = holidays or set()
    start_kst = start.astimezone(KST)
    end_kst = end.astimezone(KST)

    total_seconds = 0.0
    cur_date = start_kst.date()
    end_date = end_kst.date()

    while cur_date <= end_date:
        if _is_business_day(cur_date, holiday_set):
            window_start = datetime.combine(cur_date, WORK_START, tzinfo=KST)
            window_end = datetime.combine(cur_date, WORK_END, tzinfo=KST)
            overlap_start = max(start_kst, window_start)
            overlap_end = min(end_kst, window_end)
            if overlap_end > overlap_start:
                total_seconds += (overlap_end - overlap_start).total_seconds()
        cur_date += timedelta(days=1)

    return int(total_seconds // 60)


def compute_sla_status(
    *,
    ticket_status: str,
    sla_resolution_due_at: datetime | None,
    sla_paused_at: datetime | None,
    now_utc: datetime | None = None,
) -> tuple[str, int | None]:
    """티켓의 현재 SLA 상태(ON_TRACK/WARNING/BREACHED/PAUSED/COMPLETED)와 잔여 분(음수면 초과)을 반환합니다."""
    if ticket_status in {"RESOLVED", "CLOSED", "CANCELLED"}:
        return "COMPLETED", None
    if sla_resolution_due_at is None:
        return "ON_TRACK", None

    now = _ensure_utc(now_utc or datetime.now(UTC))
    due = _ensure_utc(sla_resolution_due_at)

    if sla_paused_at is not None:
        paused = _ensure_utc(sla_paused_at)
        remaining = int((due - paused).total_seconds() // 60)
        return "PAUSED", remaining

    remaining = int((due - now).total_seconds() // 60)
    if remaining < 0:
        return "BREACHED", remaining
    if remaining <= 60:
        return "WARNING", remaining
    return "ON_TRACK", remaining
