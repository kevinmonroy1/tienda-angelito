"""Unidades de medida y cantidades fraccionarias."""
from alembic import op
import sqlalchemy as sa
revision='6a1b2c3d4e60'
down_revision='6a1b2c3d4e5f'
branch_labels=None
depends_on=None


def upgrade():
    op.add_column('productos',sa.Column('unidad',sa.String(20),nullable=False,server_default='unidad'))
    op.alter_column('productos','unidad',server_default=None)
    for tabla,cols in {'productos':['stock','stock_minimo'],'detalle_ventas':['cantidad'],'detalle_compras':['cantidad'],'autoconsumos':['cantidad'],'movimientos_inventario':['cantidad','stock_anterior','stock_nuevo']}.items():
        for col in cols:
            op.alter_column(tabla,col,existing_type=sa.Integer(),type_=sa.Numeric(14,4),existing_nullable=False)


def downgrade():
    raise RuntimeError('La reversion perderia cantidades fraccionarias. Restaura un respaldo.')
