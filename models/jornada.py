from datetime import datetime, timezone
from extensions import db


def ahora():
    return datetime.now(timezone.utc)


class Jornada(db.Model):
    __tablename__ = 'jornadas'
    id = db.Column(db.Integer, primary_key=True)
    apertura = db.Column(db.DateTime(timezone=True), default=ahora, nullable=False)
    cierre = db.Column(db.DateTime(timezone=True))
    abierto_por = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    cerrado_por = db.Column(db.Integer, db.ForeignKey('usuarios.id'))
    efectivo_inicial = db.Column(db.Numeric(12,2), nullable=False)
    efectivo_real = db.Column(db.Numeric(12,2))
    resumen = db.Column(db.JSON)
    __table_args__ = (
        db.Index('uq_jornada_abierta', db.text('(1)'), unique=True,
                 postgresql_where=db.text('cierre IS NULL')),
        db.CheckConstraint('efectivo_inicial >= 0 AND (efectivo_real IS NULL OR efectivo_real >= 0)', name='ck_jornada_efectivo'),
    )


class Cliente(db.Model):
    __tablename__ = 'clientes'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(150), nullable=False)
    telefono = db.Column(db.String(25), nullable=False, default='')
    saldo_inicial = db.Column(db.Numeric(12,2), nullable=False, default=0)
    __table_args__ = (db.CheckConstraint('saldo_inicial >= 0', name='ck_cliente_saldo'),)


class Abono(db.Model):
    __tablename__ = 'abonos'
    id = db.Column(db.Integer, primary_key=True)
    cliente_id = db.Column(db.Integer, db.ForeignKey('clientes.id'), nullable=False)
    jornada_id = db.Column(db.Integer, db.ForeignKey('jornadas.id'), nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    fecha = db.Column(db.DateTime(timezone=True), default=ahora, nullable=False)
    metodo_pago = db.Column(db.String(20), nullable=False, default="efectivo", server_default="efectivo")
    monto = db.Column(db.Numeric(12,2), nullable=False)
    __table_args__ = (db.CheckConstraint('monto > 0', name='ck_abono_monto'), db.CheckConstraint("metodo_pago IN ('efectivo','transferencia','tarjeta')", name="ck_abonos_pago"),)


class Gasto(db.Model):
    __tablename__ = 'gastos'
    id = db.Column(db.Integer, primary_key=True)
    jornada_id = db.Column(db.Integer, db.ForeignKey('jornadas.id'), nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    fecha = db.Column(db.DateTime(timezone=True), default=ahora, nullable=False)
    concepto = db.Column(db.String(150), nullable=False)
    categoria = db.Column(db.String(50), nullable=False)
    metodo_pago = db.Column(db.String(20), nullable=False, default="efectivo", server_default="efectivo")
    monto = db.Column(db.Numeric(12,2), nullable=False)
    anulado = db.Column(db.Boolean, nullable=False, default=False)
    motivo_anulacion = db.Column(db.String(250))
    __table_args__ = (db.CheckConstraint('monto > 0', name='ck_gasto_monto'), db.CheckConstraint("metodo_pago IN ('efectivo','transferencia','tarjeta')", name="ck_gastos_pago"),)
