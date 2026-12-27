from services.cantidades import moneda
from datetime import datetime, timezone
from extensions import db


class Venta(db.Model):
    __tablename__ = "ventas"

    id = db.Column(db.Integer, primary_key=True)
    jornada_id = db.Column(db.Integer, db.ForeignKey("jornadas.id"), index=True)
    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id"),
        nullable=False
    )

    fecha = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    solicitud_id = db.Column(db.String(36))
    solicitud_hash = db.Column(db.String(64))
    cliente_id = db.Column(db.Integer, db.ForeignKey("clientes.id"))
    total = db.Column(db.Numeric(12, 2), default=0, nullable=False)
    metodo_pago = db.Column(db.String(20), default="efectivo", nullable=False)
    estado = db.Column(db.String(20), default="registrada", nullable=False)

    usuario = db.relationship("Usuario")

    detalles = db.relationship(
        "DetalleVenta",
        backref="venta",
        cascade="all, delete-orphan"
    )

    __table_args__ = (
        db.UniqueConstraint("usuario_id", "solicitud_id", name="uq_venta_solicitud"),
        db.CheckConstraint("total >= 0", name="ck_venta_total"),
        db.CheckConstraint(
            "estado IN ('registrada', 'anulada')",
            name="ck_venta_estado"
        ),
        db.CheckConstraint(
            "metodo_pago IN ('efectivo', 'tarjeta', 'transferencia', 'fiado')",
            name="ck_venta_pago"
        ),
    )


class DetalleVenta(db.Model):
    __tablename__ = "detalle_ventas"

    id = db.Column(db.Integer, primary_key=True)
    venta_id = db.Column(
        db.Integer,
        db.ForeignKey("ventas.id"),
        nullable=False
    )
    producto_id = db.Column(
        db.Integer,
        db.ForeignKey("productos.id"),
        nullable=False
    )

    cantidad = db.Column(db.Numeric(14, 4), nullable=False)
    precio_unitario = db.Column(db.Numeric(12, 2), nullable=False)

    # Guardamos el costo al momento de vender para calcular la ganancia
    costo_unitario = db.Column(db.Numeric(12, 2), nullable=False)

    producto = db.relationship("Producto")

    __table_args__ = (
        db.CheckConstraint("cantidad > 0", name="ck_detalle_venta_cantidad"),
        db.CheckConstraint("precio_unitario >= 0", name="ck_detalle_venta_precio"),
        db.CheckConstraint("costo_unitario >= 0", name="ck_detalle_venta_costo"),
    )

    @property
    def subtotal(self):
        return moneda(self.cantidad * self.precio_unitario)

    @property
    def ganancia(self):
        return moneda(self.cantidad * self.precio_unitario) - moneda(self.cantidad * self.costo_unitario)
