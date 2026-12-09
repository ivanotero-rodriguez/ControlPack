import asyncio

from flask import abort, g, jsonify, request
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app import db
from app.blueprints.api_v1 import api_v1
from app.dto.envio_dto import EnvioCreateDTO, EnvioUpdateDTO, EnvioResponseDTO
from app.handle_files import delete_file
from app.models.envio import Envio
from app.security import api_login_required, check_envio_permission
from app.services.external_service import get_city_weather


@api_v1.before_request
@api_login_required
def authenticate():
    return None


def get_envio(envio_id):
    envio = db.get_or_404(Envio, envio_id)
    check_envio_permission(envio)
    return envio


def read_json():
    if not request.is_json:
        abort(415)
    data = request.get_json()
    if not isinstance(data, dict):
        abort(400)
    return data


def serialize(envio):
    return EnvioResponseDTO.model_validate(envio).model_dump()


def invalid_data(error):
    # No se exponen valores recibidos ni excepciones internas de SQL.
    errors = [{"campo": ".".join(map(str, item["loc"])), "tipo": item["type"]}
              for item in error.errors(include_input=False, include_context=False)]
    return jsonify(error="Datos no válidos", detalles=errors), 400


@api_v1.get("/envios")
def get_all_envios():
    query = Envio.query
    if g.current_user.role != "admin":
        query = query.filter_by(user_id=g.current_user.id)
    return jsonify([serialize(envio) for envio in query.order_by(Envio.id).all()]), 200


@api_v1.get("/envios/<int:envio_id>")
def get_envio_by_id(envio_id):
    envio = get_envio(envio_id)
    data = serialize(envio)
    data.update(asyncio.run(get_city_weather(envio.ciudad)))
    return jsonify(data), 200


@api_v1.post("/envios")
def create_envio():
    try:
        data = EnvioCreateDTO(**read_json()).model_dump(mode="json")
    except ValidationError as error:
        return invalid_data(error)
    envio = Envio(**data, user_id=g.current_user.id)
    db.session.add(envio)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="Ya existe un envío con ese código."), 409
    return jsonify(serialize(envio)), 201


@api_v1.put("/envios/<int:envio_id>")
def update_envio(envio_id):
    envio = get_envio(envio_id)
    try:
        data = EnvioUpdateDTO(**read_json()).model_dump(mode="json", exclude_unset=True)
    except ValidationError as error:
        return invalid_data(error)
    if not data:
        return jsonify(error="Indica al menos un campo para actualizar."), 400
    for field, value in data.items():
        setattr(envio, field, value)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="Ya existe otro envío con ese código."), 409
    return jsonify(serialize(envio)), 200


@api_v1.delete("/envios/<int:envio_id>")
def delete_envio(envio_id):
    envio = get_envio(envio_id)
    filename = envio.filename
    db.session.delete(envio)
    db.session.commit()
    delete_file(filename)
    return jsonify(message="Envío eliminado correctamente"), 200
