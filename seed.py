"""Creación del administrador inicial, sin credenciales predeterminadas."""
import argparse
import getpass
import os

from sqlalchemy import func

from app import create_app, db
from app.models.user import User
from app.validation import validate_user


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", default="admin@example.com")
    parser.add_argument("--username", default="admin")
    args = parser.parse_args()
    app = create_app()
    email = args.email.strip().lower()
    username = args.username.strip()
    with app.app_context():
        existing = User.query.filter(func.lower(User.email) == email).first()
        if existing:
            print("Ya existe una cuenta con ese email; no se ha modificado.")
            return
        password = os.getenv("CONTROLPACK_ADMIN_PASSWORD")
        if password is None:
            password = getpass.getpass("Contraseña del administrador (mínimo 8 caracteres): ")
            if password != getpass.getpass("Repite la contraseña: "):
                raise SystemExit("Las contraseñas no coinciden.")
        error = validate_user(username, email, password)
        if error:
            raise SystemExit(error)
        admin = User(username=username, email=email, role="admin")
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        print("Administrador creado. Ya puedes iniciar sesión.")


if __name__ == "__main__":
    main()
