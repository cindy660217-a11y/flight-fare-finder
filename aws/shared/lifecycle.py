"""Subscription states: pending_payment -> active -> cancelled (paid until current_period_end) -> expired."""
import calendar
from datetime import datetime, timedelta, timezone

TAIPEI = timezone(timedelta(hours=8))
# Timestamps are compared as text, so every writer must use this one fixed-width UTC format.
FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def now():
    return datetime.now(timezone.utc).strftime(FORMAT)


def current_status(item, at):
    """The state at a moment in time. M1 rows have no status and count as unpaid."""
    status = item.get("subscription_status", "pending_payment")
    if status == "cancelled" and item.get("current_period_end", "") < at:
        return "expired"
    return status


def is_paid(item, at):
    return current_status(item, at) in ("active", "cancelled")


def one_month_after(moment):
    """Same day next month, or that month's last day, which is also how ECPay picks the billing day."""
    year, month = (moment.year + 1, 1) if moment.month == 12 else (moment.year, moment.month + 1)
    day = min(moment.day, calendar.monthrange(year, month)[1])
    return moment.replace(year=year, month=month, day=day).astimezone(timezone.utc).strftime(FORMAT)


def paid_until(ecpay_time):
    """End of the period paid for at an ECPay timestamp such as 2026/12/31 16:00:00 (Taipei time)."""
    return one_month_after(datetime.strptime(ecpay_time, "%Y/%m/%d %H:%M:%S").replace(tzinfo=TAIPEI))
