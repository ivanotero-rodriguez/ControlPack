import logging
import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, abort, g, jsonify, render_template, request, send_from_directory, session
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFError, CSRFProtect
from flasgger import Swagger

db = SQLAlchemy()
migrate = Migrate()
csrf = CSRFProtect()


def create_app(test_config=None):
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    app = Flask(__name__, static_folder="public", static_url_path="/public")
    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY"),
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL") or "sqlite:///controlpack.db",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        MAX_CONTENT_LENGTH=6 * 1024 * 1024,
        UPLOAD_ROOT=str(Path(app.root_path) / "assets"),
        SWAGGER={"title": "ControlPack API", "uiversion": 3, "openapi": "3.0.0"},
    )
    if test_config:
        app.config.update(test_config)
    if not app.config["SECRET_KEY"] or len(app.config["SECRET_KEY"]) < 32:
        raise RuntimeError("Configura SECRET_KEY con al menos 32 caracteres aleatorios en .env.")
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    Swagger(app, template_file=str(Path(app.root_path) / "openapi.yaml"))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(name)s - %(message)s")

    from app.models import User, Envio
    from .routes import main_bp
    from .blueprints.envios import envios_bp
    from .blueprints.usuarios import usuarios_bp
    from .blueprints.auth import auth_bp
    from .blueprints.api_v1 import api_v1
    from .blueprints.api_v1 import routes as api_routes

    @app.before_request
    def load_current_user():
        g.current_user = None
        user_id = session.get("user_id")
        if user_id:
            g.current_user = db.session.get(User, user_id)
            if g.current_user is None:
                session.clear()

    for blueprint in (main_bp, envios_bp, usuarios_bp, auth_bp, api_v1):
        app.register_blueprint(blueprint)
    # La API exige Basic Auth y JSON; no utiliza la sesión del navegador.
    csrf.exempt(api_v1)

    @app.errorhandler(CSRFError)
    def invalid_csrf(error):
        return render_template("error400.html", message="El formulario ha caducado o no es válido. Recarga la página."), 400

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(405)
    @app.errorhandler(413)
    @app.errorhandler(415)
    def http_error(error):
        messages = {400: "Petición no válida", 403: "No tienes permiso para acceder", 404: "Recurso no encontrado",
                    405: "Método no permitido", 413: "El archivo supera el tamaño permitido", 415: "El cuerpo debe ser JSON"}
        message = messages.get(error.code, "Error en la petición")
        if request.path.startswith("/api/v1/"):
            return jsonify(error=message), error.code
        if error.code in (403, 404):
            return render_template(f"error{error.code}.html"), error.code
        return render_template("error400.html", message=message), error.code

    @app.errorhandler(500)
    def server_error(error):
        db.session.rollback()
        if request.path.startswith("/api/v1/"):
            return jsonify(error="Error interno del servidor"), 500
        return render_template("error500.html"), 500

    def serve_asset(folder, filename):
        if g.current_user is None:
            abort(403)
        envio = Envio.query.filter_by(filename=filename).first_or_404()
        if g.current_user.role != "admin" and envio.user_id != g.current_user.id:
            abort(403)
        return send_from_directory(Path(app.config["UPLOAD_ROOT"]) / folder, filename)

    @app.get("/assets/images/<path:filename>")
    def serve_image(filename):
        return serve_asset("images", filename)

    @app.get("/assets/thumbnails/<path:filename>")
    def serve_thumb(filename):
        return serve_asset("thumbnails", filename)

    return app
