from datetime import datetime, timezone
from extensions import db


class MovimientoInventario(db.Model):
    __tablename__ = "movimientos_inventario"

    id = db.Column(db.Integer, primary_key=True)

    producto_id = db.Column(
        db.Integer,
        db.ForeignKey("productos.id"),
        nullable=False,
        index=True
    )

    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id"),
        nullable=False
    )

    tipo = db.Column(db.String(30), nullable=False)
    cantidad = db.Column(db.Numeric(14, 4), nullable=False)

    # Guardamos las existencias antes y despues del movimiento
    stock_anterior = db.Column(db.Numeric(14, 4), nullable=False)
    stock_nuevo = db.Column(db.Numeric(14, 4), nullable=False)

    referencia_id = db.Column(db.Integer)
    observaciones = db.Column(db.Text)

    fecha = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True
    )

    producto = db.relationship("Producto")
    usuario = db.relationship("Usuario")

    __table_args__ = (
        db.CheckConstraint(
            "cantidad > 0",
            name="ck_movimiento_cantidad"
        ),
        db.CheckConstraint(
            "stock_anterior >= 0 AND stock_nuevo >= 0",
            name="ck_movimiento_stock"
        ),
        db.CheckConstraint(
            "tipo IN ('compra', 'venta', 'autoconsumo', "
            "'ajuste_entrada', 'ajuste_salida', "
            "'anulacion_venta', 'anulacion_compra', 'anulacion_autoconsumo')",
            name="ck_movimiento_tipo"
        ),
        db.CheckConstraint(
            "(tipo IN ('compra', 'ajuste_entrada', 'anulacion_venta', 'anulacion_autoconsumo') "
            "AND stock_nuevo = stock_anterior + cantidad) OR "
            "(tipo IN ('venta', 'autoconsumo', 'ajuste_salida', "
            "'anulacion_compra') "
            "AND stock_nuevo = stock_anterior - cantidad)",
            name="ck_movimiento_balance"
        ),
    )
