from flask import Blueprint

envios_bp = Blueprint("envios", __name__, url_prefix="/envios")

from . import routes  # noqa: F401