from datetime import date
import re
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, StringConstraints, field_validator

def validate_fecha(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("La fecha debe tener formato YYYY-MM-DD.")
    return value


Fecha = Annotated[date, BeforeValidator(validate_fecha)]
Codigo = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=50, pattern=r"^CP")]
Nombre = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Estado = Literal["Preparado", "En tránsito", "En reparto", "Entregado"]


class EnvioCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
    codigo: Codigo
    destinatario: Nombre
    ciudad: Nombre
    estado: Estado
    fecha: Fecha


class EnvioUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
    codigo: Codigo | None = None
    destinatario: Nombre | None = None
    ciudad: Nombre | None = None
    estado: Estado | None = None
    fecha: Fecha | None = None

    @field_validator("codigo", "destinatario", "ciudad", "estado", "fecha", mode="before")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("El campo no puede ser null; omítelo para conservar su valor.")
        return value


class EnvioResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    codigo: str
    destinatario: str
    ciudad: str
    estado: str
    fecha: str
    filename: str | None = None
    user_id: str
