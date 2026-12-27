from datetime import datetime, timezone
from flask import has_request_context
from flask_login import current_user
from sqlalchemy import event, inspect
from sqlalchemy.orm import Session
from models.auditoria import Auditoria

TABLAS = {'productos','categorias','proveedores','usuarios','ventas','compras','autoconsumos','gastos','abonos','clientes','jornadas'}
EXCLUIR = {'password_hash','solicitud_hash','solicitud_id'}


def seguro(v):
    if v is None or isinstance(v,(str,int,float,bool,dict,list)):
        return v
    return str(v)


@event.listens_for(Session, 'after_flush')
def registrar(session, context):
    # La auditoría comparte la transacción de la operación original.
    if not has_request_context():
        return
    usuario = current_user.id if current_user.is_authenticated else None
    filas = []
    for objetos, accion in ((session.new,'crear'),(session.dirty,'editar'),(session.deleted,'eliminar')):
        for obj in objetos:
            tabla = getattr(obj,'__tablename__',None)
            if tabla not in TABLAS:
                continue
            estado = inspect(obj)
            cambios = {}
            for col in estado.mapper.column_attrs:
                k = col.key
                if k in EXCLUIR:
                    if k == 'password_hash' and accion == 'editar' and estado.attrs[k].history.has_changes():
                        cambios['contraseña'] = 'modificada'
                    continue
                h = estado.attrs[k].history
                if accion == 'editar':
                    if h.has_changes():
                        cambios[k] = {'antes':seguro(h.deleted[0]) if h.deleted else None,'despues':seguro(h.added[0]) if h.added else None}
                else:
                    cambios[k] = seguro(getattr(obj,k))
            if cambios:
                filas.append(dict(fecha=datetime.now(timezone.utc),usuario_id=usuario,tabla=tabla,registro_id=obj.id,accion=accion,cambios=cambios))
    if filas:
        session.connection().execute(Auditoria.__table__.insert(),filas)
