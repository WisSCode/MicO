"""Casos de uso de pedidos. Toda escritura pasa por aquí, dentro de una transacción."""

from collections import defaultdict
from decimal import Decimal

from django.conf import settings
from django.contrib.gis.db.models.functions import Distance
from django.db import transaction

from apps.accounts.models import CourierProfile, Role, User
from apps.addresses.models import Address
from apps.addresses.services import get_address
from apps.cart.models import Cart, CartItem
from apps.catalog.services import unit_price, validate_selection
from apps.common.exceptions import (
    Conflict,
    Forbidden,
    InvalidTransition,
    NotFound,
    ValidationFailed,
)
from apps.common.geo import to_meters
from apps.merchants.models import Merchant
from apps.orders.models import (
    Checkout,
    Order,
    OrderItem,
    OrderItemOption,
    OrderStatusChange,
    PaymentMethod,
)
from apps.orders.states import ACTIVE_STATUSES, TERMINAL_STATUSES, TRANSITIONS, OrderStatus
from apps.payments import services as payments
from apps.payments.models import Payment, PaymentStatus
from apps.realtime import events


def _assert_merchant_can_deliver(merchant: Merchant, address: Address) -> None:
    if not merchant.is_accepting_orders():
        raise ValidationFailed(f"«{merchant.name}» no está recibiendo pedidos en este momento.")
    distance = (
        Merchant.objects.filter(pk=merchant.pk)
        .annotate(distance=Distance("location", address.location))
        .values_list("distance", flat=True)
        .get()
    )
    if to_meters(distance) > merchant.delivery_radius_m:
        raise ValidationFailed(f"«{merchant.name}» no entrega en la dirección seleccionada.")


def _create_order(
    *,
    checkout: Checkout,
    customer: User,
    merchant: Merchant,
    lines: list[CartItem],
    address: Address,
    notes: str,
) -> Order:
    """Crea un pedido recalculando todo desde la base de datos (nunca desde el cliente)."""
    priced: list[tuple[CartItem, Decimal, list[int]]] = []
    subtotal = Decimal("0")
    for line in lines:
        product = line.product
        if not product.is_available:
            raise ValidationFailed(f"«{product.name}» ya no está disponible.")
        options = validate_selection(product, [option.id for option in line.options.all()])
        price = unit_price(product, options)
        subtotal += price * line.quantity
        priced.append((line, price, [option.id for option in options]))

    order = Order.objects.create(
        checkout=checkout,
        customer=customer,
        merchant=merchant,
        payment_method=checkout.payment_method,
        notes=notes,
        subtotal=subtotal,
        delivery_fee=merchant.delivery_fee,
        total=subtotal + merchant.delivery_fee,
        customer_name=customer.display_name,
        customer_phone=customer.phone,
        delivery_label=address.label,
        delivery_address=address.line,
        delivery_reference=address.reference,
        delivery_location=address.location,
    )

    for line, price, option_ids in priced:
        item = OrderItem.objects.create(
            order=order,
            product=line.product,
            product_name=line.product.name,
            unit_price=price,
            quantity=line.quantity,
            notes=line.notes,
            line_total=price * line.quantity,
        )
        OrderItemOption.objects.bulk_create(
            OrderItemOption(item=item, name=option.name, price_delta=option.price_delta)
            for option in line.options.all()
            if option.id in option_ids
        )

    OrderStatusChange.objects.create(
        order=order,
        from_status="",
        to_status=OrderStatus.PENDING,
        actor=customer,
        note="Pedido creado",
    )
    return order


@transaction.atomic
def place_order(
    *,
    customer: User,
    address_id: int,
    payment_method: str,
    notes_by_merchant: dict[int, str] | None = None,
) -> Checkout:
    """Convierte el carrito del cliente en una compra con un pedido por comercio.

    Todo ocurre en una transacción: si cualquier comercio rechaza el pedido, no se crea nada
    y el carrito queda intacto. Los precios y totales se calculan en el servidor.
    """
    if payment_method not in PaymentMethod.values:
        raise ValidationFailed("El método de pago no es válido.")
    address = get_address(user=customer, address_id=address_id)

    try:
        cart = Cart.objects.select_for_update().get(user=customer)  # evita doble envío simultáneo
    except Cart.DoesNotExist as exc:
        raise ValidationFailed("Tu carrito está vacío.") from exc
    items = list(cart.items.select_related("product__merchant").prefetch_related("options"))
    if not items:
        raise ValidationFailed("Tu carrito está vacío.")

    by_merchant: dict[int, list[CartItem]] = defaultdict(list)
    for item in items:
        by_merchant[item.product.merchant_id].append(item)

    notes_by_merchant = notes_by_merchant or {}
    checkout = Checkout.objects.create(
        customer=customer, payment_method=payment_method, total=Decimal("0")
    )
    grand_total = Decimal("0")
    for merchant_id, lines in by_merchant.items():
        merchant = lines[0].product.merchant
        _assert_merchant_can_deliver(merchant, address)
        order = _create_order(
            checkout=checkout,
            customer=customer,
            merchant=merchant,
            lines=lines,
            address=address,
            notes=notes_by_merchant.get(merchant_id, ""),
        )
        grand_total += order.total

    checkout.total = grand_total
    checkout.save(update_fields=["total", "updated_at"])
    cart.items.all().delete()
    payments.start_payment(checkout_id=checkout.pk, method=payment_method, amount=grand_total)
    for order_id in checkout.orders.values_list("pk", flat=True):
        events.order_changed(order_id)
    return checkout


def _assert_actor_may_transition(order: Order, actor: User, allowed_roles: frozenset[str]) -> None:
    """El rol debe estar permitido y, salvo ADMIN, el actor debe ser parte del pedido."""
    if actor.role not in allowed_roles:
        raise Forbidden("Tu rol no puede realizar este cambio de estado.")
    if actor.role == Role.ADMIN:
        return
    owns_order = {
        Role.CUSTOMER: order.customer_id == actor.id,
        Role.MERCHANT: order.merchant.owner_id == actor.id,
        Role.COURIER: order.courier is not None and order.courier.user_id == actor.id,
    }.get(Role(actor.role), False)
    if not owns_order:
        raise Forbidden("Este pedido no te pertenece.")


@transaction.atomic
def transition_order(*, order_id: int, to_status: str, actor: User, note: str = "") -> Order:
    """Mueve un pedido a un nuevo estado validando transición, rol y titularidad.

    Bloquea la fila del pedido (``SELECT ... FOR UPDATE``) para que dos cambios simultáneos
    no se pisen, y deja registro en el historial.
    """
    try:
        order = (
            Order.objects.select_for_update(of=("self",))
            .select_related("merchant", "courier__user")
            .get(pk=order_id)
        )
    except Order.DoesNotExist as exc:
        raise NotFound("El pedido no existe.") from exc

    if to_status not in OrderStatus.values:
        raise ValidationFailed("El estado solicitado no existe.")
    allowed_roles = TRANSITIONS.get(order.status, {}).get(to_status)
    if allowed_roles is None:
        current = order.get_status_display()
        target = OrderStatus(to_status).label
        raise InvalidTransition(f"No se puede pasar de «{current}» a «{target}».")
    _assert_actor_may_transition(order, actor, allowed_roles)
    if to_status == OrderStatus.ACCEPTED and not is_paid_or_cash(order):
        raise Conflict("El pago de este pedido aún no está confirmado.")
    if to_status == OrderStatus.ON_THE_WAY and order.courier_id is None:
        raise Conflict("El pedido aún no tiene repartidor asignado.")

    return _apply_status(order, to_status, actor=actor, note=note)


def is_paid_or_cash(order: Order) -> bool:
    return order.payment_method == PaymentMethod.CASH or bool(
        Payment.objects.filter(
            checkout_id=order.checkout_id, status=PaymentStatus.SUCCEEDED
        ).exists()
    )


def _apply_status(order: Order, to_status: str, *, actor: User | None, note: str) -> Order:
    """Guarda el cambio ya validado y sus efectos. La fila debe estar bloqueada."""
    previous = order.status
    order.status = to_status
    order.save(update_fields=["status", "updated_at"])
    OrderStatusChange.objects.create(
        order=order, from_status=previous, to_status=to_status, actor=actor, note=note
    )

    if order.courier_id and to_status in TERMINAL_STATUSES:
        CourierProfile.objects.filter(pk=order.courier_id).update(
            availability=CourierProfile.Availability.AVAILABLE
        )
    if to_status == OrderStatus.CANCELLED:
        payments.refund(checkout_id=order.checkout_id, amount=order.total)
    if to_status in TERMINAL_STATUSES and order.payment_method == PaymentMethod.CASH:
        # Serializa los cierres de una misma compra: sin esto, dos entregas simultáneas se ven
        # mutuamente como pendientes y el efectivo nunca se marca como cobrado. Solo en efectivo:
        # los pagos en línea bloquean la compra antes que sus pedidos (evita interbloqueos).
        Checkout.objects.select_for_update(no_key=True).get(pk=order.checkout_id)
        pending = Order.objects.filter(checkout_id=order.checkout_id, status__in=ACTIVE_STATUSES)
        delivered = Order.objects.filter(
            checkout_id=order.checkout_id, status=OrderStatus.DELIVERED
        )
        if delivered.exists() and not pending.exists():
            payments.mark_collected(checkout_id=order.checkout_id)
    events.order_changed(order.pk)
    return order


@transaction.atomic
def expire_order(*, order_id: int) -> bool:
    """Cancela un pedido que sigue pendiente (acción del sistema, sin actor)."""
    order = (
        Order.objects.select_for_update().filter(pk=order_id, status=OrderStatus.PENDING).first()
    )
    if order is None:
        return False
    _apply_status(order, OrderStatus.CANCELLED, actor=None, note="Caducado sin confirmar")
    return True


@transaction.atomic
def settle_simulated_payment(*, customer: User, checkout_id: int, succeeded: bool) -> Payment:
    """Resultado de un pago simulado. Si falla, se cancelan los pedidos de la compra."""
    payment = (
        Payment.objects.select_for_update()
        .filter(checkout_id=checkout_id, checkout__customer=customer, provider="simulated")
        .first()
    )
    if payment is None or not settings.PAYMENTS_SIMULATED:
        raise NotFound("El pago no existe.")
    if payment.status != PaymentStatus.PENDING:
        raise Conflict("Este pago ya fue procesado.")
    orders = Order.objects.select_for_update().filter(
        checkout_id=checkout_id, status=OrderStatus.PENDING
    )
    if succeeded and not orders.exists():
        raise Conflict("Los pedidos de esta compra ya no están pendientes.")
    payment.status = PaymentStatus.SUCCEEDED if succeeded else PaymentStatus.FAILED
    payment.save(update_fields=["status", "updated_at"])
    for order in orders:
        if succeeded:
            events.order_changed(order.pk)
        else:
            _apply_status(order, OrderStatus.CANCELLED, actor=None, note="Pago rechazado")
    # Si algún pedido se canceló antes de pagar, se devuelve su parte
    if succeeded:
        for order in Order.objects.filter(checkout_id=checkout_id, status=OrderStatus.CANCELLED):
            payments.refund(checkout_id=checkout_id, amount=order.total)
        payment.refresh_from_db()
    return payment
