from services.cantidades import moneda
from datetime import datetime, timezone
from extensions import db


class Autoconsumo(db.Model):
    __tablename__ = "autoconsumos"

    id = db.Column(db.Integer, primary_key=True)
    jornada_id = db.Column(db.Integer, db.ForeignKey("jornadas.id"), index=True)

    grupo = db.Column(db.String(36), index=True)
    anulado = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    motivo_anulacion = db.Column(db.String(250))
    anulado_por = db.Column(db.Integer, db.ForeignKey("usuarios.id"))
    anulado_en = db.Column(db.DateTime(timezone=True))

    producto_id = db.Column(
        db.Integer,
        db.ForeignKey("productos.id"),
        nullable=False
    )

    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id"),
        nullable=False
    )

    cantidad = db.Column(db.Numeric(14, 4), nullable=False)
    costo_unitario = db.Column(db.Numeric(12, 2), nullable=False)
    responsable = db.Column(db.String(100), nullable=False)
    motivo = db.Column(db.String(250))

    fecha = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    producto = db.relationship("Producto")
    usuario = db.relationship("Usuario", foreign_keys=[usuario_id])

    __table_args__ = (
        db.CheckConstraint(
            "cantidad > 0",
            name="ck_autoconsumo_cantidad"
        ),
        db.CheckConstraint(
            "costo_unitario >= 0",
            name="ck_autoconsumo_costo"
        ),
    )

    # Calculamos cuanto representa el consumo para la tienda
    @property
    def costo_total(self):
        return moneda(self.cantidad * self.costo_unitario)
