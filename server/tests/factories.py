"""Fábricas de datos de prueba (factory-boy)."""

from decimal import Decimal

import factory
from django.contrib.gis.geos import Point
from factory.django import DjangoModelFactory

from apps.accounts.models import CourierProfile, Role, User
from apps.addresses.models import Address
from apps.catalog.models import Category, Option, OptionGroup, Product
from apps.common.models import ApprovalStatus
from apps.merchants.models import Merchant
from apps.orders.models import Checkout, Order
from apps.orders.states import OrderStatus

# Puntos de referencia en la Ciudad de Panamá (lng, lat)
OBARRIO = Point(-79.5222, 8.9893, srid=4326)
CASCO_VIEJO = Point(-79.5365, 8.9524, srid=4326)
BELLA_VISTA = Point(-79.5290, 8.9770, srid=4326)  # a ~1.5 km de Obarrio
COLON = Point(-79.9000, 9.3600, srid=4326)  # a ~50 km: fuera de cualquier cobertura


class UserFactory(DjangoModelFactory):
    class Meta:
        model = User

    email = factory.Sequence(lambda n: f"user{n}@example.com")
    full_name = "Usuario de Prueba"
    phone = "6000-0000"
    role = Role.CUSTOMER
    password = "!sin-clave"  # contraseña inutilizable


class MerchantFactory(DjangoModelFactory):
    class Meta:
        model = Merchant

    owner = factory.SubFactory(UserFactory, role=Role.MERCHANT)
    name = factory.Sequence(lambda n: f"Comercio {n}")
    address_line = "Calle 50, Obarrio"
    location = OBARRIO
    delivery_fee = Decimal("1.00")
    is_open = True
    approval_status = ApprovalStatus.APPROVED


class CategoryFactory(DjangoModelFactory):
    class Meta:
        model = Category

    merchant = factory.SubFactory(MerchantFactory)
    name = factory.Sequence(lambda n: f"Categoría {n}")


class ProductFactory(DjangoModelFactory):
    class Meta:
        model = Product

    merchant = factory.SubFactory(MerchantFactory)
    name = factory.Sequence(lambda n: f"Producto {n}")
    price = Decimal("5.00")


class OptionGroupFactory(DjangoModelFactory):
    class Meta:
        model = OptionGroup

    product = factory.SubFactory(ProductFactory)
    name = "Extras"
    min_select = 0
    max_select = 2


class OptionFactory(DjangoModelFactory):
    class Meta:
        model = Option

    group = factory.SubFactory(OptionGroupFactory)
    name = factory.Sequence(lambda n: f"Opción {n}")
    price_delta = Decimal("0.50")


class AddressFactory(DjangoModelFactory):
    class Meta:
        model = Address

    user = factory.SubFactory(UserFactory)
    label = "Casa"
    line = "Calle 47, Bella Vista"
    location = BELLA_VISTA


class CourierProfileFactory(DjangoModelFactory):
    class Meta:
        model = CourierProfile

    user = factory.SubFactory(UserFactory, role=Role.COURIER)
    approval_status = ApprovalStatus.APPROVED
    availability = CourierProfile.Availability.AVAILABLE


def make_order(status: str = OrderStatus.PENDING, **kwargs: object) -> Order:
    """Crea un pedido directamente en el estado indicado (para probar transiciones)."""
    customer = kwargs.pop("customer", None) or UserFactory()
    merchant = kwargs.pop("merchant", None) or MerchantFactory()
    checkout = Checkout.objects.create(customer=customer, payment_method="cash", total=11)
    return Order.objects.create(
        checkout=checkout,
        customer=customer,
        merchant=merchant,
        status=status,
        payment_method="cash",
        subtotal=10,
        delivery_fee=1,
        total=11,
        customer_name="Ana",
        delivery_label="Casa",
        delivery_address="Calle 1",
        delivery_location=BELLA_VISTA,
        **kwargs,
    )
