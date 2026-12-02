from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError as DjangoValidationError

from apps.catalog.models import Product
from apps.catalog.services import unit_price, validate_selection
from apps.common.exceptions import ValidationFailed
from tests.factories import (
    CategoryFactory,
    MerchantFactory,
    OptionFactory,
    OptionGroupFactory,
    ProductFactory,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def product() -> Product:
    return ProductFactory(price=Decimal("8.00"))


def test_selection_without_options_is_valid_when_no_minimum(product: Product) -> None:
    OptionGroupFactory(product=product, min_select=0)

    assert validate_selection(product, []) == []


def test_selection_returns_chosen_options(product: Product) -> None:
    group = OptionGroupFactory(product=product, max_select=2)
    a, b = OptionFactory(group=group), OptionFactory(group=group)

    assert set(validate_selection(product, [a.id, b.id])) == {a, b}


def test_selection_rejects_duplicates(product: Product) -> None:
    option = OptionFactory(group=OptionGroupFactory(product=product))

    with pytest.raises(ValidationFailed, match="dos veces"):
        validate_selection(product, [option.id, option.id])


def test_selection_rejects_option_from_another_product(product: Product) -> None:
    foreign = OptionFactory()

    with pytest.raises(ValidationFailed, match="no pertenece"):
        validate_selection(product, [foreign.id])


def test_selection_rejects_unavailable_option(product: Product) -> None:
    option = OptionFactory(group=OptionGroupFactory(product=product), is_available=False)

    with pytest.raises(ValidationFailed, match="no está disponible"):
        validate_selection(product, [option.id])


def test_selection_enforces_group_minimum(product: Product) -> None:
    OptionGroupFactory(product=product, name="Tamaño", min_select=1, max_select=1)

    with pytest.raises(ValidationFailed, match="al menos 1 en «Tamaño»"):
        validate_selection(product, [])


def test_selection_enforces_group_maximum(product: Product) -> None:
    group = OptionGroupFactory(product=product, name="Extras", max_select=1)
    a, b = OptionFactory(group=group), OptionFactory(group=group)

    with pytest.raises(ValidationFailed, match="como máximo 1 en «Extras»"):
        validate_selection(product, [a.id, b.id])


def test_unit_price_adds_option_surcharges(product: Product) -> None:
    group = OptionGroupFactory(product=product)
    options = [
        OptionFactory(group=group, price_delta=Decimal("1.00")),
        OptionFactory(group=group, price_delta=Decimal("0.75")),
    ]

    assert unit_price(product, options) == Decimal("9.75")
    assert unit_price(product, []) == Decimal("8.00")


def test_product_category_must_belong_to_same_merchant() -> None:
    product = ProductFactory()
    product.category = CategoryFactory(merchant=MerchantFactory())

    with pytest.raises(DjangoValidationError):
        product.clean()

    product.category = CategoryFactory(merchant=product.merchant)
    product.clean()


def test_string_representations() -> None:
    product = ProductFactory(name="Pizza")
    group = OptionGroupFactory(product=product, name="Extras")
    option = OptionFactory(group=group, name="Queso")
    category = CategoryFactory(merchant=product.merchant, name="Pizzas")

    assert str(product) == "Pizza"
    assert str(group) == "Pizza · Extras"
    assert str(option) == "Queso"
    assert str(category).endswith("· Pizzas")
