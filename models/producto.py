from extensions import db


class Producto(db.Model):
    __tablename__ = "productos"

    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), unique=True, nullable=False)
    unidad = db.Column(db.String(20), nullable=False, default="unidad")
    nombre = db.Column(db.String(150), nullable=False)
    descripcion = db.Column(db.Text)
    precio_compra = db.Column(db.Numeric(12, 2), nullable=False)
    precio_venta = db.Column(db.Numeric(12, 2), nullable=False)
    stock = db.Column(db.Numeric(14, 4), default=0, nullable=False)
    stock_minimo = db.Column(db.Numeric(14, 4), default=5, nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)

    # Relacionamos cada producto con su categoria
    categoria_id = db.Column(
        db.Integer,
        db.ForeignKey("categorias.id"),
        nullable=False
    )

    categoria = db.relationship("Categoria", backref="productos")

    # Evitamos precios y existencias negativas
    __table_args__ = (
        db.CheckConstraint("stock >= 0", name="ck_producto_stock"),
        db.CheckConstraint("stock_minimo >= 0", name="ck_producto_stock_minimo"),
        db.CheckConstraint("precio_compra >= 0", name="ck_producto_compra"),
        db.CheckConstraint("precio_venta >= 0", name="ck_producto_venta"),
    )

    @property
    def stock_bajo(self):
        return self.stock <= self.stock_minimo

    def __repr__(self):
        return f"<Producto {self.nombre}>"
