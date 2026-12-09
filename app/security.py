from functools import wraps

from flask import abort, flash, g, jsonify, redirect, request, url_for
from sqlalchemy import func

from app.models.user import User


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.current_user is None:
            flash("Debes iniciar sesión.", "error")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if g.current_user.role != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def api_login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        auth = request.authorization
        user = None
        if auth and auth.type.lower() == "basic" and auth.username and auth.password:
            user = User.query.filter(func.lower(User.email) == auth.username.strip().lower()).first()
        if user is None or len(auth.password) > 128 or not user.check_password(auth.password):
            response = jsonify(error="Credenciales no válidas. Utiliza HTTP Basic con email y contraseña.")
            response.status_code = 401
            response.headers["WWW-Authenticate"] = 'Basic realm="ControlPack", charset="UTF-8"'
            return response
        g.current_user = user
        return view(*args, **kwargs)
    return wrapped


def check_envio_permission(envio):
    if g.current_user.role != "admin" and envio.user_id != g.current_user.id:
        abort(403)
