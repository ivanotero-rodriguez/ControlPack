from flask import render_template, request, redirect, url_for, g, flash
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from . import usuarios_bp
from app import db
from app.models.user import User
from app.handle_files import delete_file
from app.security import admin_required
from app.validation import validate_user


@usuarios_bp.before_request
@admin_required
def require_admin():
    # Se aplica a todas las rutas del módulo, incluidas las futuras.
    return None


def get_usuario(usuario_id):
    return db.get_or_404(User, usuario_id)


def read_form():
    return (request.form.get("username", "").strip(),
            request.form.get("email", "").strip().lower(),
            request.form.get("password", ""))


@usuarios_bp.get("/")
def list_usuarios():
    return render_template("usuarios/list.html", usuarios=User.query.order_by(User.username).all())


@usuarios_bp.get("/new")
def new_usuario():
    return render_template("usuarios/new.html")


@usuarios_bp.post("/")
def create_usuario():
    username, email, password = read_form()
    error = validate_user(username, email, password)
    if error:
        flash(error, "error")
        return redirect(url_for("usuarios.new_usuario"))
    if User.query.filter(func.lower(User.email) == email).first():
        flash("Ya existe un usuario con ese email.", "error")
        return redirect(url_for("usuarios.new_usuario"))
    usuario = User(username=username, email=email, role="user")
    usuario.set_password(password)
    db.session.add(usuario)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Ya existe un usuario con ese email.", "error")
        return redirect(url_for("usuarios.new_usuario"))
    flash("Usuario creado.", "success")
    return redirect(url_for("usuarios.list_usuarios"))


@usuarios_bp.get("/<string:usuario_id>")
def show_usuario(usuario_id):
    return render_template("usuarios/show.html", usuario=get_usuario(usuario_id))


@usuarios_bp.get("/<string:usuario_id>/edit")
def edit_usuario(usuario_id):
    return render_template("usuarios/edit.html", usuario=get_usuario(usuario_id))


@usuarios_bp.route("/<string:usuario_id>", methods=["POST", "PUT"])
def update_usuario(usuario_id):
    usuario = get_usuario(usuario_id)
    username, email, password = read_form()
    error = validate_user(username, email, password, require_password=False)
    if error:
        flash(error, "error")
        return redirect(url_for("usuarios.edit_usuario", usuario_id=usuario.id))
    if User.query.filter(func.lower(User.email) == email, User.id != usuario.id).first():
        flash("Ya existe otro usuario con ese email.", "error")
        return redirect(url_for("usuarios.edit_usuario", usuario_id=usuario.id))
    usuario.username, usuario.email = username, email
    if password:
        usuario.set_password(password)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Ya existe otro usuario con ese email.", "error")
        return redirect(url_for("usuarios.edit_usuario", usuario_id=usuario.id))
    flash("Usuario editado.", "success")
    return redirect(url_for("usuarios.list_usuarios"))


@usuarios_bp.route("/<string:usuario_id>/delete", methods=["POST", "DELETE"])
def delete_usuario(usuario_id):
    usuario = get_usuario(usuario_id)
    if usuario.id == g.current_user.id:
        flash("No puedes eliminar tu propia cuenta de administrador.", "error")
        return redirect(url_for("usuarios.list_usuarios"))
    filenames = [envio.filename for envio in usuario.envios if envio.filename]
    db.session.delete(usuario)
    db.session.commit()
    for filename in filenames:
        delete_file(filename)
    flash("Usuario y sus envíos eliminados.", "success")
    return redirect(url_for("usuarios.list_usuarios"))
