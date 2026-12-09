from app import db


class Envio(db.Model):
    __tablename__ = "envio"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    codigo = db.Column(db.String(50), nullable=False, unique=True)
    destinatario = db.Column(db.String(100), nullable=False)
    ciudad = db.Column(db.String(100), nullable=False)
    estado = db.Column(db.String(50), nullable=False)
    fecha = db.Column(db.String(20), nullable=False)
    filename = db.Column(db.String(120), nullable=True, unique=True)

    # Relación con usuario
    user_id = db.Column(db.String(36), db.ForeignKey("user.id"), nullable=False)
    user = db.relationship("User", back_populates="envios")

    def __repr__(self):
        return f"<Envio {self.codigo}>"