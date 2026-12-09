import re

from pydantic import ValidationError


def validation_message(error: ValidationError):
    """Mensaje breve sin devolver los datos de entrada al cliente."""
    item = error.errors(include_input=False, include_context=False)[0]
    field = str(item["loc"][0]) if item["loc"] else "datos"
    return f"Revisa el campo {field}: valor no válido."


def validate_user(username, email, password, require_password=True):
    if not username or len(username) > 80:
        return "El nombre de usuario debe tener entre 1 y 80 caracteres."
    if len(email) > 120 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        return "Introduce un email válido de hasta 120 caracteres."
    if (require_password or password) and not 8 <= len(password) <= 128:
        return "La contraseña debe tener entre 8 y 128 caracteres."
    return None
