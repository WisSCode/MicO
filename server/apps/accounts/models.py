from typing import Any, ClassVar

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.db.models.functions import Lower

from apps.common.models import ApprovalStatus, TimeStampedModel


class Role(models.TextChoices):
    CUSTOMER = "customer", "Cliente"
    MERCHANT = "merchant", "Comercio"
    COURIER = "courier", "Repartidor"
    ADMIN = "admin", "Administrador"


class UserManager(BaseUserManager["User"]):
    use_in_migrations = True

    def _create_user(self, email: str, password: str | None, **extra: Any) -> "User":
        if not email:
            raise ValueError("El correo electrónico es obligatorio.")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def get_by_natural_key(self, username: str | None) -> "User":
        """El inicio de sesión no distingue mayúsculas en el correo."""
        return self.get(email__iexact=username)

    def create_user(self, email: str, password: str | None = None, **extra: Any) -> "User":
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email: str, password: str | None = None, **extra: Any) -> "User":
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("role", Role.ADMIN)
        if not extra["is_staff"] or not extra["is_superuser"]:
            raise ValueError("Un superusuario debe tener is_staff e is_superuser en True.")
        return self._create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin, TimeStampedModel):
    email = models.EmailField("correo electrónico", unique=True)
    full_name = models.CharField("nombre completo", max_length=150, blank=True)
    phone = models.CharField("teléfono", max_length=20, blank=True)
    role = models.CharField("rol", max_length=20, choices=Role, default=Role.CUSTOMER)
    avatar = models.ImageField("foto de perfil", upload_to="avatars/", blank=True)
    is_active = models.BooleanField("activo", default=True)
    is_staff = models.BooleanField("acceso al admin", default=False)
    # Solo el registro público lo activa; las cuentas creadas por un administrador no
    email_pending = models.BooleanField("correo sin confirmar", default=False)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"
        constraints = [
            # El correo es único sin distinguir mayúsculas
            models.UniqueConstraint(Lower("email"), name="user_email_ci_unique"),
        ]

    def __str__(self) -> str:
        return self.email

    @property
    def display_name(self) -> str:
        return self.full_name or self.email.split("@")[0]


class CourierProfile(TimeStampedModel):
    class Availability(models.TextChoices):
        OFFLINE = "offline", "Fuera de línea"
        AVAILABLE = "available", "Disponible"
        BUSY = "busy", "Ocupado"

    class Vehicle(models.TextChoices):
        MOTORCYCLE = "motorcycle", "Motocicleta"
        BICYCLE = "bicycle", "Bicicleta"
        CAR = "car", "Automóvil"
        ON_FOOT = "on_foot", "A pie"

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="courier_profile",
        limit_choices_to={"role": Role.COURIER},
    )
    approval_status = models.CharField(
        "aprobación", max_length=20, choices=ApprovalStatus, default=ApprovalStatus.PENDING
    )
    availability = models.CharField(
        "disponibilidad", max_length=20, choices=Availability, default=Availability.OFFLINE
    )
    vehicle_type = models.CharField(
        "vehículo", max_length=20, choices=Vehicle, default=Vehicle.MOTORCYCLE
    )

    class Meta:
        verbose_name = "perfil de repartidor"
        verbose_name_plural = "perfiles de repartidor"

    def __str__(self) -> str:
        return f"Repartidor {self.user.display_name}"
