from flask import render_template, request, redirect, url_for, g, flash
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from . import envios_bp
from app import db
from app.dto.envio_dto import EnvioCreateDTO
from app.models.envio import Envio
from app.handle_files import save_file, delete_file
from app.security import login_required, check_envio_permission
from app.validation import validation_message

ESTADOS_VALIDOS = ["Preparado", "En tránsito", "En reparto", "Entregado"]


def get_envio(envio_id):
    envio = db.get_or_404(Envio, envio_id)
    check_envio_permission(envio)
    return envio


def read_form():
    return EnvioCreateDTO(**{field: request.form.get(field, "") for field in EnvioCreateDTO.model_fields}).model_dump(mode="json")


@envios_bp.get("/")
@login_required
def list_envios():
    codigo = request.args.get("codigo", "").strip()
    estado = request.args.get("estado", "").strip()
    query = Envio.query
    if g.current_user.role != "admin":
        query = query.filter_by(user_id=g.current_user.id)
    if codigo:
        query = query.filter(Envio.codigo.ilike(f"%{codigo}%"))
    if estado:
        query = query.filter_by(estado=estado)
    return render_template("envios/list.html", envios=query.order_by(Envio.id).all(),
                           filtro_codigo=codigo, filtro_estado=estado, estados=ESTADOS_VALIDOS)


@envios_bp.get("/new")
@login_required
def new_envio():
    return render_template("envios/new.html")


@envios_bp.post("/")
@login_required
def create_envio():
    try:
        data = read_form()
    except ValidationError as error:
        flash(validation_message(error), "error")
        return redirect(url_for("envios.new_envio"))
    if Envio.query.filter_by(codigo=data["codigo"]).first():
        flash("Ya existe un envío con ese código.", "error")
        return redirect(url_for("envios.new_envio"))
    filename, error = save_file(request.files.get("imagen"))
    if error:
        flash(error, "error")
        return redirect(url_for("envios.new_envio"))
    nuevo = Envio(**data, filename=filename, user_id=g.current_user.id)
    db.session.add(nuevo)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        delete_file(filename)
        flash("Ya existe un envío con ese código.", "error")
        return redirect(url_for("envios.new_envio"))
    flash("Envío creado.", "success")
    return redirect(url_for("envios.list_envios"))


@envios_bp.get("/<int:envio_id>")
@login_required
def show_envio(envio_id):
    return render_template("envios/show.html", envio=get_envio(envio_id))


@envios_bp.get("/<int:envio_id>/edit")
@login_required
def edit_envio(envio_id):
    return render_template("envios/edit.html", envio=get_envio(envio_id))


@envios_bp.route("/<int:envio_id>", methods=["POST", "PUT"])
@login_required
def update_envio(envio_id):
    envio = get_envio(envio_id)
    try:
        data = read_form()
    except ValidationError as error:
        flash(validation_message(error), "error")
        return redirect(url_for("envios.edit_envio", envio_id=envio.id))
    if Envio.query.filter(Envio.codigo == data["codigo"], Envio.id != envio.id).first():
        flash("Ya existe otro envío con ese código.", "error")
        return redirect(url_for("envios.edit_envio", envio_id=envio.id))
    old_filename = envio.filename
    new_filename = None
    image = request.files.get("imagen")
    if image and image.filename:
        new_filename, error = save_file(image)
        if error:
            flash(error, "error")
            return redirect(url_for("envios.edit_envio", envio_id=envio.id))
    for field, value in data.items():
        setattr(envio, field, value)
    if new_filename:
        envio.filename = new_filename
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        delete_file(new_filename)
        flash("Ya existe otro envío con ese código.", "error")
        return redirect(url_for("envios.edit_envio", envio_id=envio.id))
    if new_filename:
        delete_file(old_filename)
    flash("Envío editado.", "success")
    return redirect(url_for("envios.list_envios"))


@envios_bp.route("/<int:envio_id>/delete", methods=["POST", "DELETE"])
@login_required
def delete_envio(envio_id):
    envio = get_envio(envio_id)
    filename = envio.filename
    db.session.delete(envio)
    db.session.commit()
    delete_file(filename)
    flash("Envío borrado.", "success")
    return redirect(url_for("envios.list_envios"))
