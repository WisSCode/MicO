"""Errores de dominio.

Los servicios lanzan estas excepciones; la capa HTTP (Fase 2) las traduce a respuestas:
``ValidationFailed`` -> 400, ``Forbidden`` -> 403, ``NotFound`` -> 404, ``Conflict`` -> 409.
"""


class DomainError(Exception):
    """Error base de una regla de negocio incumplida."""

    code = "domain_error"
    default_message = "No se pudo completar la operación."

    def __init__(self, message: str | None = None, *, code: str | None = None) -> None:
        self.message = message or self.default_message
        if code is not None:
            self.code = code
        super().__init__(self.message)


class ValidationFailed(DomainError):
    code = "validation_failed"
    default_message = "Los datos enviados no son válidos."


class Forbidden(DomainError):
    code = "forbidden"
    default_message = "No tienes permiso para realizar esta acción."


class NotFound(DomainError):
    code = "not_found"
    default_message = "El recurso solicitado no existe."


class Conflict(DomainError):
    code = "conflict"
    default_message = "La operación entra en conflicto con el estado actual."


class InvalidTransition(Conflict):
    code = "invalid_transition"
    default_message = "El cambio de estado solicitado no es válido."
