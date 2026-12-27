"""Control operativo, pagos y reversión de autoconsumo."""
from alembic import op
import sqlalchemy as sa
revision = '6a1b2c3d4e61'
down_revision = '6a1b2c3d4e60'
branch_labels = None
depends_on = None


def upgrade():
    for tabla in ('compras', 'abonos', 'gastos'):
        op.add_column(tabla, sa.Column('metodo_pago', sa.String(20), nullable=False, server_default='efectivo'))
        op.create_check_constraint('ck_'+tabla+'_pago', tabla, "metodo_pago IN ('efectivo','transferencia','tarjeta')")
    for col in ('costo_anterior','precio_anterior'):
        op.add_column('detalle_compras', sa.Column(col, sa.Numeric(12,2)))
    op.add_column('autoconsumos',sa.Column('grupo',sa.String(36)))
    op.create_index('ix_autoconsumos_grupo','autoconsumos',['grupo'])
    op.add_column('autoconsumos',sa.Column('anulado',sa.Boolean(),nullable=False,server_default=sa.false()))
    op.add_column('autoconsumos',sa.Column('motivo_anulacion',sa.String(250)))
    op.add_column('autoconsumos',sa.Column('anulado_por',sa.Integer()))
    op.create_foreign_key('fk_autoconsumo_anulado_por','autoconsumos','usuarios',['anulado_por'],['id'])
    op.add_column('autoconsumos',sa.Column('anulado_en',sa.DateTime(timezone=True)))
    for nombre in ('ck_movimiento_tipo','ck_movimiento_balance'):
        op.drop_constraint(nombre,'movimientos_inventario',type_='check')
    op.create_check_constraint('ck_movimiento_tipo','movimientos_inventario',"tipo IN ('compra','venta','autoconsumo','ajuste_entrada','ajuste_salida','anulacion_venta','anulacion_compra','anulacion_autoconsumo')")
    op.create_check_constraint('ck_movimiento_balance','movimientos_inventario',"(tipo IN ('compra','ajuste_entrada','anulacion_venta','anulacion_autoconsumo') AND stock_nuevo = stock_anterior + cantidad) OR (tipo IN ('venta','autoconsumo','ajuste_salida','anulacion_compra') AND stock_nuevo = stock_anterior - cantidad)")
    op.add_column('ventas',sa.Column('solicitud_id',sa.String(36)))
    op.add_column('ventas',sa.Column('solicitud_hash',sa.String(64)))
    op.create_unique_constraint('uq_venta_solicitud','ventas',['usuario_id','solicitud_id'])
    op.create_table('auditoria',sa.Column('id',sa.Integer(),primary_key=True),sa.Column('fecha',sa.DateTime(timezone=True),nullable=False),sa.Column('usuario_id',sa.Integer(),sa.ForeignKey('usuarios.id')),sa.Column('tabla',sa.String(60),nullable=False),sa.Column('registro_id',sa.Integer()),sa.Column('accion',sa.String(15),nullable=False),sa.Column('cambios',sa.JSON(),nullable=False))


def downgrade():
    raise RuntimeError('Restaura un respaldo previo para evitar perder información de operaciones.')
