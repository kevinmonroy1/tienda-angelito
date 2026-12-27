from services.cantidades import moneda
from datetime import datetime, timezone
from extensions import db


class Compra(db.Model):
    __tablename__ = "compras"

    id = db.Column(db.Integer, primary_key=True)
    jornada_id = db.Column(db.Integer, db.ForeignKey("jornadas.id"), index=True)
    metodo_pago = db.Column(db.String(20), nullable=False, default="efectivo", server_default="efectivo")
    numero_factura = db.Column(db.String(50))
    proveedor_id = db.Column(
        db.Integer,
        db.ForeignKey("proveedores.id"),
        nullable=False
    )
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

    total = db.Column(db.Numeric(12, 2), default=0, nullable=False)
    observaciones = db.Column(db.Text)
    estado = db.Column(db.String(20), default="registrada", nullable=False)

    proveedor = db.relationship("Proveedor")
    usuario = db.relationship("Usuario")

    # Una compra puede contener varios productos
    detalles = db.relationship(
        "DetalleCompra",
        backref="compra",
        cascade="all, delete-orphan"
    )

    __table_args__ = (
        db.CheckConstraint("total >= 0", name="ck_compra_total"), db.CheckConstraint("metodo_pago IN ('efectivo','transferencia','tarjeta')", name="ck_compras_pago"),
        db.CheckConstraint(
            "estado IN ('registrada', 'anulada')",
            name="ck_compra_estado"
        ),
    )


class DetalleCompra(db.Model):
    __tablename__ = "detalle_compras"

    id = db.Column(db.Integer, primary_key=True)
    compra_id = db.Column(
        db.Integer,
        db.ForeignKey("compras.id"),
        nullable=False
    )
    producto_id = db.Column(
        db.Integer,
        db.ForeignKey("productos.id"),
        nullable=False
    )

    cantidad = db.Column(db.Numeric(14, 4), nullable=False)
    costo_unitario = db.Column(db.Numeric(12, 2), nullable=False)

    costo_anterior = db.Column(db.Numeric(12, 2))
    precio_anterior = db.Column(db.Numeric(12, 2))
    producto = db.relationship("Producto")

    __table_args__ = (
        db.CheckConstraint("cantidad > 0", name="ck_detalle_compra_cantidad"),
        db.CheckConstraint("costo_unitario >= 0", name="ck_detalle_compra_costo"),
    )

    @property
    def subtotal(self):
        return moneda(self.cantidad * self.costo_unitario)
