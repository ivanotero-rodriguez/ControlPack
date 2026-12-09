import base64
from io import BytesIO
from pathlib import Path
import re

from PIL import Image
import pytest
from flask_migrate import upgrade
from sqlalchemy import inspect

from app import create_app, db
from app.handle_files import delete_file
from app.models.envio import Envio
from app.models.user import User
from conftest import PASSWORD


def csrf(client, path="/auth/login"):
    html = client.get(path).get_data(as_text=True)
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def login(client, user="alice"):
    return client.post("/auth/login", data={"email": f"{user}@example.com", "password": PASSWORD,
                                           "csrf_token": csrf(client)})


def auth(user="alice", password=PASSWORD):
    value = base64.b64encode(f"{user}@example.com:{password}".encode()).decode()
    return {"Authorization": f"Basic {value}"}


def payload(**changes):
    data = {"codigo": "CP-NUEVO", "destinatario": "Prueba", "ciudad": "Madrid",
            "estado": "Preparado", "fecha": "2026-03-03"}
    return data | changes


def image():
    stream = BytesIO()
    Image.new("RGB", (200, 200), "navy").save(stream, format="PNG")
    stream.seek(0)
    return stream


def test_secret_is_required(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "")
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app()


def test_migration_creates_tables(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test-secret-with-more-than-32-characters",
                      "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'migration.db').as_posix()}"})
    with app.app_context():
        upgrade(directory=str(Path(__file__).resolve().parents[1] / "migrations"))
        tables = inspect(db.engine).get_table_names()
        assert {"user", "envio", "alembic_version"} <= set(tables)
        db.session.remove()
        db.engine.dispose()


def test_public_pages_and_swagger(client):
    for path in ["/", "/about", "/auth/login", "/auth/register", "/apidocs/"]:
        assert client.get(path).status_code == 200
    spec = client.get("/apispec_1.json").get_json()
    assert spec["openapi"] == "3.0.0"
    assert spec["components"]["securitySchemes"]["basicAuth"]["scheme"] == "basic"


@pytest.mark.parametrize("path", ["/envios/", "/envios/new", "/envios/1", "/envios/1/edit", "/usuarios/", "/usuarios/new", "/usuarios/alice", "/usuarios/alice/edit"])
def test_private_web_requires_login(client, path):
    response = client.get(path)
    assert response.status_code == 302
    assert "/auth/login" in response.location


def test_csrf_required_for_login_and_mutations(client):
    assert client.post("/auth/login", data={"email": "alice@example.com", "password": PASSWORD}).status_code == 400
    login(client)
    assert client.post("/envios/", data=payload()).status_code == 400
    assert client.post("/auth/logout").status_code == 400


def test_registration_normalizes_email_and_cannot_create_admin(client, app):
    data = {"username": "Nuevo", "email": "NUEVO@example.com", "password": PASSWORD,
            "role": "admin", "csrf_token": csrf(client, "/auth/register")}
    assert client.post("/auth/register", data=data).status_code == 302
    with app.app_context():
        user = User.query.filter_by(email="nuevo@example.com").one()
        assert user.role == "user" and user.check_password(PASSWORD)
        assert user.password_hash != PASSWORD
    data["csrf_token"] = csrf(client, "/auth/register")
    client.post("/auth/register", data=data)
    with app.app_context():
        assert User.query.filter_by(email="nuevo@example.com").count() == 1


def test_weak_password_is_rejected(client, app):
    client.post("/auth/register", data={"username": "Nuevo", "email": "nuevo@example.com", "password": "1234",
                                        "csrf_token": csrf(client, "/auth/register")})
    with app.app_context():
        assert User.query.filter_by(email="nuevo@example.com").first() is None


@pytest.mark.parametrize("path", ["/usuarios/", "/usuarios/new", "/usuarios/bob", "/usuarios/bob/edit"])
def test_user_cannot_access_administration(client, path):
    login(client)
    assert client.get(path).status_code == 403


def test_user_cannot_change_or_delete_other_users(client, app):
    login(client)
    token = csrf(client, "/envios/")
    assert client.post("/usuarios/bob", data={"csrf_token": token, "username": "alterado", "email": "x@example.com"}).status_code == 403
    assert client.post("/usuarios/bob/delete", data={"csrf_token": token}).status_code == 403
    with app.app_context():
        assert db.session.get(User, "bob").username == "bob"


def test_web_visibility_and_ownership(client, app):
    login(client)
    html = client.get("/envios/").get_data(as_text=True)
    assert "CP-ALICE" in html and "CP-BOB" not in html
    assert client.get("/envios/2").status_code == 403
    assert client.get("/envios/2/edit").status_code == 403
    token = csrf(client, "/envios/")
    assert client.post("/envios/2", data=payload() | {"csrf_token": token}).status_code == 403
    assert client.post("/envios/2/delete", data={"csrf_token": token}).status_code == 403
    with app.app_context():
        assert db.session.get(Envio, 2).codigo == "CP-BOB"


def test_web_create_edit_delete_and_duplicate(client, app):
    login(client)
    token = csrf(client, "/envios/new")
    client.post("/envios/", data=payload() | {"csrf_token": token, "user_id": "bob"})
    with app.app_context():
        envio = Envio.query.filter_by(codigo="CP-NUEVO").one()
        new_id = envio.id
        assert envio.user_id == "alice"
    token = csrf(client, f"/envios/{new_id}/edit")
    client.post(f"/envios/{new_id}", data=payload(codigo="CP-BOB") | {"csrf_token": token})
    with app.app_context():
        assert db.session.get(Envio, new_id).codigo == "CP-NUEVO"
    client.post(f"/envios/{new_id}", data=payload(estado="Entregado") | {"csrf_token": token})
    with app.app_context():
        assert db.session.get(Envio, new_id).estado == "Entregado"
    client.post(f"/envios/{new_id}/delete", data={"csrf_token": token})
    with app.app_context():
        assert db.session.get(Envio, new_id) is None


@pytest.mark.parametrize("changes", [{"codigo": "XX"}, {"estado": "inventado"}, {"fecha": "2026-02-31"}, {"destinatario": " "}, {"ciudad": "x" * 101}])
def test_invalid_web_payload_is_not_saved(client, app, changes):
    login(client)
    client.post("/envios/", data=payload(**changes) | {"csrf_token": csrf(client, "/envios/new")})
    with app.app_context():
        assert Envio.query.count() == 2


def test_api_requires_basic_even_with_browser_session(client):
    assert client.get("/api/v1/envios").status_code == 401
    login(client)
    assert client.get("/api/v1/envios").status_code == 401
    assert client.get("/api/v1/envios", headers=auth(password="incorrecta")).status_code == 401
    assert client.get("/api/v1/envios", headers={"Authorization": "Bearer token"}).status_code == 401


def test_api_visibility_and_ownership(client):
    response = client.get("/api/v1/envios", headers=auth())
    assert [row["id"] for row in response.get_json()] == [1]
    assert len(client.get("/api/v1/envios", headers=auth("admin")).get_json()) == 2
    for method in ["get", "put", "delete"]:
        response = getattr(client, method)("/api/v1/envios/2", headers=auth(), **({"json": {"estado": "Entregado"}} if method == "put" else {}))
        assert response.status_code == 403 and response.is_json
    own = client.get("/api/v1/envios/1", headers=auth()).get_json()
    assert own["weather"]["temperature"] == 18


def test_api_crud_and_duplicate_rollback(client, app):
    response = client.post("/api/v1/envios", headers=auth(), json=payload())
    assert response.status_code == 201
    new_id = response.get_json()["id"]
    assert response.get_json()["user_id"] == "alice"
    assert client.post("/api/v1/envios", headers=auth(), json=payload()).status_code == 409
    assert client.put(f"/api/v1/envios/{new_id}", headers=auth(), json={"codigo": "CP-BOB"}).status_code == 409
    response = client.put(f"/api/v1/envios/{new_id}", headers=auth(), json={"estado": "Entregado"})
    assert response.status_code == 200 and response.get_json()["estado"] == "Entregado"
    assert client.delete(f"/api/v1/envios/{new_id}", headers=auth()).status_code == 200
    assert client.get(f"/api/v1/envios/{new_id}", headers=auth()).status_code == 404


@pytest.mark.parametrize("changes", [{"fecha": "2026-02-31"}, {"fecha": 0}, {"fecha": "2026-03-01T00:00:00"}, {"estado": "otro"}, {"codigo": "XX"}, {"destinatario": " "}, {"user_id": "bob"}, {"filename": "../../archivo.txt"}])
def test_api_rejects_invalid_or_readonly_fields(client, changes):
    response = client.post("/api/v1/envios", headers=auth(), json=payload(**changes))
    assert response.status_code == 400 and response.is_json


def test_api_invalid_json_nulls_and_empty_update(client):
    for body in ["{", "[]", "null", '"hola"']:
        response = client.post("/api/v1/envios", headers=auth(), data=body, content_type="application/json")
        assert response.status_code == 400 and response.is_json
    assert client.post("/api/v1/envios", headers=auth(), data=payload()).status_code == 415
    assert client.put("/api/v1/envios/1", headers=auth(), json={"estado": None}).status_code == 400
    assert client.put("/api/v1/envios/1", headers=auth(), json={}).status_code == 400


def test_image_upload_privacy_and_removal(client, app):
    login(client)
    client.post("/envios/", data=payload() | {"csrf_token": csrf(client, "/envios/new"), "imagen": (image(), "prueba.png")})
    with app.app_context():
        envio = Envio.query.filter_by(codigo="CP-NUEVO").one()
        filename, envio_id = envio.filename, envio.id
        root = Path(app.config["UPLOAD_ROOT"])
        assert (root / "images" / filename).exists()
        with Image.open(root / "thumbnails" / filename) as thumb:
            assert max(thumb.size) <= 150
    assert client.get(f"/assets/images/{filename}").status_code == 200
    stranger = app.test_client()
    assert stranger.get(f"/assets/images/{filename}").status_code == 403
    login(stranger, "bob")
    assert stranger.get(f"/assets/thumbnails/{filename}").status_code == 403
    assert client.delete(f"/api/v1/envios/{envio_id}", headers=auth()).status_code == 200
    assert not (root / "images" / filename).exists()
    assert not (root / "thumbnails" / filename).exists()


def test_invalid_image_is_rejected_without_orphans(client, app):
    login(client)
    client.post("/envios/", data=payload() | {"csrf_token": csrf(client, "/envios/new"), "imagen": (BytesIO(b"no es una imagen"), "falsa.png")})
    with app.app_context():
        assert Envio.query.count() == 2
    root = Path(app.config["UPLOAD_ROOT"])
    assert not list(root.rglob("*.png"))


def test_delete_file_refuses_parent_paths(app, tmp_path):
    outside = tmp_path / "archivo.txt"
    outside.write_text("conservar", encoding="utf-8")
    with app.app_context():
        delete_file("../../archivo.txt")
        delete_file("..\\archivo.txt")
    assert outside.read_text(encoding="utf-8") == "conservar"


def test_admin_user_management_and_cascade(client, app):
    login(client, "admin")
    token = csrf(client, "/usuarios/")
    assert client.get("/usuarios/").status_code == 200
    client.post("/usuarios/", data={"username": "Creado", "email": "creado@example.com", "password": PASSWORD, "csrf_token": token})
    with app.app_context():
        user_id = User.query.filter_by(email="creado@example.com").one().id
    client.post(f"/usuarios/{user_id}", data={"username": "Editado", "email": "editado@example.com", "password": "", "csrf_token": token})
    with app.app_context():
        assert db.session.get(User, user_id).username == "Editado"
    client.post("/usuarios/admin/delete", data={"csrf_token": token})
    with app.app_context():
        assert db.session.get(User, "admin") is not None
    client.post("/usuarios/bob/delete", data={"csrf_token": token})
    with app.app_context():
        assert db.session.get(User, "bob") is None and db.session.get(Envio, 2) is None


def test_logout_ends_web_access(client):
    login(client)
    response = client.post("/auth/logout", data={"csrf_token": csrf(client, "/envios/")})
    assert response.status_code == 302
    assert client.get("/envios/").status_code == 302


def test_admin_can_manage_other_users_shipments(client, app):
    response = client.put("/api/v1/envios/2", headers=auth("admin"), json={"estado": "Entregado"})
    assert response.status_code == 200 and response.get_json()["user_id"] == "bob"
    assert client.delete("/api/v1/envios/2", headers=auth("admin")).status_code == 200
    with app.app_context():
        assert db.session.get(Envio, 2) is None


def test_replacing_image_removes_previous_files(client, app):
    login(client)
    token = csrf(client, "/envios/1/edit")
    client.post("/envios/1", data=payload(codigo="CP-ALICE") | {"csrf_token": token, "imagen": (image(), "primera.png")})
    with app.app_context():
        old = db.session.get(Envio, 1).filename
    client.post("/envios/1", data=payload(codigo="CP-ALICE") | {"csrf_token": token, "imagen": (image(), "segunda.png")})
    with app.app_context():
        new = db.session.get(Envio, 1).filename
    root = Path(app.config["UPLOAD_ROOT"])
    assert old != new and (root / "images" / new).exists()
    assert not (root / "images" / old).exists() and not (root / "thumbnails" / old).exists()


def test_large_image_is_rejected(client, app):
    login(client)
    client.post("/envios/", data=payload() | {"csrf_token": csrf(client, "/envios/new"), "imagen": (BytesIO(b"x" * (5 * 1024 * 1024 + 1)), "grande.png")})
    with app.app_context():
        assert Envio.query.count() == 2


def test_stale_session_is_cleared(client):
    with client.session_transaction() as session:
        session["user_id"] = "usuario-inexistente"
        session["role"] = "admin"
    assert client.get("/usuarios/").status_code == 302
