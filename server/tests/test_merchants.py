from datetime import datetime, time
from zoneinfo import ZoneInfo

import pytest
from django.db import IntegrityError, transaction

from apps.common.models import ApprovalStatus
from apps.merchants.models import BusinessHours
from tests.factories import MerchantFactory

pytestmark = pytest.mark.django_db

PANAMA = ZoneInfo("America/Panama")
MONDAY_NOON = datetime(2025, 6, 2, 12, 0, tzinfo=PANAMA)  # lunes
MONDAY_NIGHT = datetime(2025, 6, 2, 23, 0, tzinfo=PANAMA)


def test_slug_is_generated_and_unique() -> None:
    first = MerchantFactory(name="Pizzería Casco")
    second = MerchantFactory(name="Pizzería Casco")

    assert first.slug == "pizzeria-casco"
    assert second.slug == "pizzeria-casco-2"


def test_not_accepting_orders_when_pending_suspended_or_closed() -> None:
    assert not MerchantFactory(approval_status=ApprovalStatus.PENDING).is_accepting_orders()
    assert not MerchantFactory(approval_status=ApprovalStatus.SUSPENDED).is_accepting_orders()
    assert not MerchantFactory(is_open=False).is_accepting_orders()


def test_accepting_orders_without_schedule_when_open() -> None:
    assert MerchantFactory().is_accepting_orders()


def test_accepting_orders_respects_business_hours() -> None:
    merchant = MerchantFactory()
    BusinessHours.objects.create(
        merchant=merchant, weekday=0, opens_at=time(9, 0), closes_at=time(18, 0)
    )

    assert merchant.is_accepting_orders(at=MONDAY_NOON)
    assert not merchant.is_accepting_orders(at=MONDAY_NIGHT)


def test_hours_must_open_before_closing() -> None:
    merchant = MerchantFactory()

    with pytest.raises(IntegrityError), transaction.atomic():
        BusinessHours.objects.create(
            merchant=merchant, weekday=1, opens_at=time(18, 0), closes_at=time(9, 0)
        )


def test_string_representations() -> None:
    merchant = MerchantFactory(name="Burger Obarrio")
    hours = BusinessHours.objects.create(
        merchant=merchant, weekday=0, opens_at=time(9, 0), closes_at=time(18, 0)
    )

    assert str(merchant) == "Burger Obarrio"
    assert str(hours) == "Burger Obarrio · Lunes 09:00-18:00"
