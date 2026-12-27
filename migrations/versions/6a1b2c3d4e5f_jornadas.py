"""Jornadas, clientes, abonos y gastos sin eliminar datos anteriores."""
from alembic import op
import sqlalchemy as sa
revision = '6a1b2c3d4e5f'
down_revision = '550e3d99afda'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('jornadas', sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('apertura', sa.DateTime(timezone=True), nullable=False),
        sa.Column('cierre', sa.DateTime(timezone=True)),
        sa.Column('abierto_por', sa.Integer, sa.ForeignKey('usuarios.id'), nullable=False),
        sa.Column('cerrado_por', sa.Integer, sa.ForeignKey('usuarios.id')),
        sa.Column('efectivo_inicial', sa.Numeric(12,2), nullable=False),
        sa.Column('efectivo_real', sa.Numeric(12,2)), sa.Column('resumen', sa.JSON),
        sa.CheckConstraint('efectivo_inicial >= 0 AND (efectivo_real IS NULL OR efectivo_real >= 0)', name='ck_jornada_efectivo'))
    op.execute('CREATE UNIQUE INDEX uq_jornada_abierta ON jornadas ((1)) WHERE cierre IS NULL')
    op.create_table('clientes', sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('nombre', sa.String(150), nullable=False), sa.Column('telefono', sa.String(25), nullable=False),
        sa.Column('saldo_inicial', sa.Numeric(12,2), nullable=False), sa.CheckConstraint('saldo_inicial >= 0', name='ck_cliente_saldo'))
    for tabla in ('ventas','compras','autoconsumos'):
        op.add_column(tabla, sa.Column('jornada_id', sa.Integer, nullable=True))
        op.create_foreign_key('fk_'+tabla+'_jornada', tabla, 'jornadas', ['jornada_id'], ['id'])
        op.create_index('ix_'+tabla+'_jornada_id', tabla, ['jornada_id'])
    op.add_column('ventas', sa.Column('cliente_id', sa.Integer))
    op.create_foreign_key('fk_ventas_cliente', 'ventas', 'clientes', ['cliente_id'], ['id'])
    op.drop_constraint('ck_venta_pago', 'ventas', type_='check')
    op.create_check_constraint('ck_venta_pago','ventas',"metodo_pago IN ('efectivo','tarjeta','transferencia','fiado')")
    for tabla in ('abonos','gastos'):
        extra = [sa.Column('cliente_id', sa.Integer, sa.ForeignKey('clientes.id'), nullable=False)] if tabla=='abonos' else [sa.Column('concepto',sa.String(150),nullable=False),sa.Column('categoria',sa.String(50),nullable=False),sa.Column('anulado',sa.Boolean,nullable=False),sa.Column('motivo_anulacion',sa.String(250))]
        op.create_table(tabla, sa.Column('id',sa.Integer,primary_key=True),sa.Column('jornada_id',sa.Integer,sa.ForeignKey('jornadas.id'),nullable=False),sa.Column('usuario_id',sa.Integer,sa.ForeignKey('usuarios.id'),nullable=False),sa.Column('fecha',sa.DateTime(timezone=True),nullable=False),sa.Column('monto',sa.Numeric(12,2),nullable=False),*extra,sa.CheckConstraint('monto > 0',name='ck_'+tabla[:-1]+'_monto'))


def downgrade():
    raise RuntimeError('La reversion eliminaria jornadas y deudas. Restaura un respaldo verificado.')
