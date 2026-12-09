import pytest
from werkzeug.security import generate_password_hash

from app import create_app, db
from app.models.user import User
from app.models.envio import Envio

PASSWORD = "ControlPack-test-2026"
PASSWORD_HASH = generate_password_hash(PASSWORD)


@pytest.fixture
def app(tmp_path, monkeypatch):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "controlpack-testing-only-secret-32-characters",
        "SQLALCHEMY_DATABASE_URI": "sqlite://",
        "UPLOAD_ROOT": str(tmp_path / "assets"),
    })

    async def weather(_city):
        return {"weather": {"temperature": 18}}

    monkeypatch.setattr("app.blueprints.api_v1.routes.get_city_weather", weather)
    with app.app_context():
        db.create_all()
        for user_id, role in [("alice", "user"), ("bob", "user"), ("admin", "admin")]:
            db.session.add(User(id=user_id, username=user_id, email=f"{user_id}@example.com",
                                role=role, password_hash=PASSWORD_HASH))
        db.session.flush()
        db.session.add_all([
            Envio(id=1, codigo="CP-ALICE", destinatario="Cliente A", ciudad="Madrid", estado="Preparado", fecha="2026-03-01", user_id="alice"),
            Envio(id=2, codigo="CP-BOB", destinatario="Cliente B", ciudad="Valencia", estado="En reparto", fecha="2026-03-02", user_id="bob"),
        ])
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()
