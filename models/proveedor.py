from datetime import datetime, timezone
from extensions import db


class Proveedor(db.Model):
    __tablename__ = "proveedores"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(150), nullable=False)
    nit = db.Column(db.String(20))
    contacto = db.Column(db.String(100))
    telefono = db.Column(db.String(25))
    correo = db.Column(db.String(150))
    direccion = db.Column(db.Text)
    activo = db.Column(db.Boolean, default=True, nullable=False)

    fecha_registro = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    def __repr__(self):
        return f"<Proveedor {self.nombre}>"
