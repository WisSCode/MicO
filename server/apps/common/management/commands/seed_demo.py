"""Carga datos de demostración (solo desarrollo). Es idempotente: se puede ejecutar varias veces."""

from datetime import time
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import CourierProfile, Role, User
from apps.addresses.models import Address
from apps.catalog.models import Category, Option, OptionGroup, Product
from apps.common.geo import point_from_lat_lng
from apps.common.models import ApprovalStatus
from apps.merchants.models import BusinessHours, Merchant

DEFAULT_PASSWORD = "mico-demo-123"  # solo para desarrollo (el comando exige DEBUG=True)

# Cada comercio: datos básicos y menú {categoría: [(producto, precio, descripción)]}
MERCHANTS: list[dict[str, Any]] = [
    {
        "name": "Pizzería Casco",
        "owner": "pizzeria@mico.test",
        "lat": 8.9524,
        "lng": -79.5365,
        "address": "Av. B, Casco Viejo",
        "fee": "1.50",
        "menu": {
            "Pizzas": [
                ("Margarita", "8.50", "Tomate, mozzarella y albahaca"),
                ("Pepperoni", "9.75", "Pepperoni y mozzarella"),
            ],
            "Bebidas": [("Refresco", "1.50", "Lata 355 ml")],
        },
    },
    {
        "name": "Burger Obarrio",
        "owner": "burger@mico.test",
        "lat": 8.9893,
        "lng": -79.5222,
        "address": "Calle 50, Obarrio",
        "fee": "1.00",
        "menu": {
            "Hamburguesas": [
                ("Clásica", "6.50", "Carne, queso, lechuga y tomate"),
                ("Doble queso", "8.25", "Doble carne y doble queso"),
            ],
            "Acompañamientos": [("Papas fritas", "2.50", "Porción grande")],
        },
    },
]


class Command(BaseCommand):
    help = "Carga usuarios, comercios, menús y direcciones de demostración (solo con DEBUG=True)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--password", default=DEFAULT_PASSWORD, help="Contraseña de las cuentas demo"
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("seed_demo solo puede ejecutarse con DEBUG=True.")
        password: str = options["password"]

        users = self._create_users(password)
        self._create_merchants(users)
        self._create_customer_address(users["cliente@mico.test"])

        self.stdout.write(self.style.SUCCESS("Datos de demostración listos."))
        self.stdout.write(f"Contraseña de todas las cuentas demo: {password}")
        for email in users:
            self.stdout.write(f"  - {email}")

    def _create_users(self, password: str) -> dict[str, User]:
        spec = {
            "admin@mico.test": (Role.ADMIN, "Admin MicO"),
            "cliente@mico.test": (Role.CUSTOMER, "Cliente Demo"),
            "pizzeria@mico.test": (Role.MERCHANT, "Dueño Pizzería"),
            "burger@mico.test": (Role.MERCHANT, "Dueño Burger"),
            "repartidor@mico.test": (Role.COURIER, "Repartidor Demo"),
        }
        users: dict[str, User] = {}
        for email, (role, name) in spec.items():
            user, created = User.objects.get_or_create(
                email=email,
                defaults={"role": role, "full_name": name, "phone": "6000-0000"},
            )
            if created:
                user.set_password(password)
                user.is_staff = role == Role.ADMIN
                user.is_superuser = role == Role.ADMIN
                user.save()
            users[email] = user
        CourierProfile.objects.get_or_create(
            user=users["repartidor@mico.test"],
            defaults={"approval_status": ApprovalStatus.APPROVED},
        )
        return users

    def _create_merchants(self, users: dict[str, User]) -> None:
        for spec in MERCHANTS:
            merchant, _ = Merchant.objects.get_or_create(
                name=spec["name"],
                defaults={
                    "owner": users[spec["owner"]],
                    "address_line": spec["address"],
                    "location": point_from_lat_lng(spec["lat"], spec["lng"]),
                    "delivery_fee": Decimal(spec["fee"]),
                    "approval_status": ApprovalStatus.APPROVED,
                    "is_open": True,
                    "description": f"Comercio de demostración: {spec['name']}",
                },
            )
            for weekday in range(7):
                BusinessHours.objects.get_or_create(
                    merchant=merchant,
                    weekday=weekday,
                    opens_at=time(0, 0),
                    closes_at=time(23, 59),
                )
            for position, (category_name, products) in enumerate(spec["menu"].items()):
                category, _ = Category.objects.get_or_create(
                    merchant=merchant, name=category_name, defaults={"position": position}
                )
                for name, price, description in products:
                    product, created = Product.objects.get_or_create(
                        merchant=merchant,
                        name=name,
                        defaults={
                            "category": category,
                            "price": Decimal(price),
                            "description": description,
                        },
                    )
                    if created and category_name in {"Pizzas", "Hamburguesas"}:
                        self._add_extras(product)

    @staticmethod
    def _add_extras(product: Product) -> None:
        group = OptionGroup.objects.create(
            product=product, name="Extras", min_select=0, max_select=2
        )
        Option.objects.bulk_create(
            [
                Option(group=group, name="Queso extra", price_delta=Decimal("1.00")),
                Option(group=group, name="Tocineta", price_delta=Decimal("1.25")),
            ]
        )

    def _create_customer_address(self, customer: User) -> None:
        # Bella Vista, Ciudad de Panamá: dentro del radio de ambos comercios
        Address.objects.get_or_create(
            user=customer,
            label="Casa",
            defaults={
                "line": "Calle 47, Bella Vista",
                "reference": "Edificio azul",
                "location": point_from_lat_lng(8.9770, -79.5290),
                "is_default": True,
            },
        )
