from flask import render_template, request, redirect, url_for, flash, session
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from . import auth_bp
from app import db
from app.models.user import User
from app.validation import validate_user


@auth_bp.get("/login")
def login():
    return render_template("auth/login.html")


@auth_bp.post("/login")
def login_post():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    user = User.query.filter(func.lower(User.email) == email).first()
    if not password or len(password) > 128 or user is None or not user.check_password(password):
        flash("Email o contraseña incorrectos.", "error")
        return redirect(url_for("auth.login"))
    session.clear()
    session["user_id"] = user.id
    session.permanent = True
    flash("Sesión iniciada.", "success")
    return redirect(url_for("envios.list_envios"))


@auth_bp.get("/register")
def register():
    return render_template("auth/register.html")


@auth_bp.post("/register")
def register_post():
    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    error = validate_user(username, email, password)
    if error:
        flash(error, "error")
        return redirect(url_for("auth.register"))
    if User.query.filter(func.lower(User.email) == email).first():
        flash("Ya existe un usuario con ese email.", "error")
        return redirect(url_for("auth.register"))
    user = User(username=username, email=email, role="user")
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Ya existe un usuario con ese email.", "error")
        return redirect(url_for("auth.register"))
    flash("Usuario registrado correctamente.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.post("/logout")
def logout():
    session.clear()
    flash("Sesión cerrada.", "success")
    return redirect("/")
