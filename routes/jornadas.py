from datetime import datetime, timezone, date, time, timedelta
from zoneinfo import ZoneInfo
from services.valoracion import metodo_pago
from flask import Blueprint, jsonify, request, current_app
from flask_login import current_user
from sqlalchemy import select, func
from sqlalchemy.exc import SQLAlchemyError
from extensions import db
from models import Jornada, Cliente, Abono, Gasto, Usuario, Venta, Compra, Autoconsumo, Producto, Proveedor, Categoria, DetalleVenta, DetalleCompra, MovimientoInventario
from services.jornada import bloquear_jornada, exigir_jornada, resumen, dinero, saldo
from services.inventario import ErrorInventario
from permissions import roles_requeridos

jornadas = Blueprint('jornadas', __name__, url_prefix='/api')
GT = ZoneInfo('America/Guatemala')
ROLES = ('administrador','vendedor')


def datos():
    d = request.get_json(silent=True)
    if not isinstance(d, dict):
        raise ValueError('Datos invalidos')
    return d


def texto(d, k, maximo, obligatorio=True):
    v = d.get(k, '')
    if not isinstance(v, str) or len(v.strip()) > maximo or (obligatorio and not v.strip()):
        raise ValueError(k + ' invalido')
    return v.strip()


def nombre(uid):
    u = db.session.get(Usuario, uid) if uid else None
    return u.nombre if u else None


def serializar(j):
    r = j.resumen if j.cierre else resumen(j)
    if current_user.rol != 'administrador':
        r = {k:v for k,v in r.items() if k not in ('costo_ventas','ganancia_bruta','autoconsumo')}
    return dict(id=j.id, apertura=j.apertura.astimezone(GT).isoformat(), cierre=j.cierre.astimezone(GT).isoformat() if j.cierre else None, abierto_por=nombre(j.abierto_por), cerrado_por=nombre(j.cerrado_por), resumen=r)


def error(e):
    db.session.rollback()
    if isinstance(e, SQLAlchemyError):
        current_app.logger.exception('Error de jornada')
        return jsonify(error='No se pudo completar la operacion'), 500
    return jsonify(error=str(e)), 400


@jornadas.get('/jornada')
@roles_requeridos(*ROLES)
def estado():
    j = bloquear_jornada()
    if not j:
        return jsonify(jornada=None, actividad=[])
    eventos=[]
    for modelo, etiqueta, monto, filtro in (
        (Venta,'Venta','total',Venta.estado=='registrada'),
        (Compra,'Compra de mercancía','total',Compra.estado=='registrada'),
        (Abono,'Abono recibido','monto',True),
        (Gasto,'Gasto','monto',Gasto.anulado.is_(False)),
    ):
        for x in db.session.scalars(select(modelo).where(modelo.jornada_id==j.id,filtro).order_by(modelo.fecha.desc()).limit(6)):
            eventos.append(dict(fecha=x.fecha.isoformat(),concepto=etiqueta+(' · '+x.metodo_pago if modelo is Venta else ' · '+x.concepto if modelo is Gasto else ''),monto=str(getattr(x,monto)),salida=modelo in (Compra,Gasto)))
    return jsonify(jornada=serializar(j),actividad=sorted(eventos,key=lambda x:x['fecha'],reverse=True)[:6])


@jornadas.post('/jornada/abrir')
@roles_requeridos(*ROLES)
def abrir():
    try:
        d = datos()
        if bloquear_jornada():
            return jsonify(error='Ya existe una jornada abierta'), 409
        j = Jornada(abierto_por=current_user.id, efectivo_inicial=dinero(d.get('efectivo_inicial')))
        db.session.add(j)
        db.session.flush()
        salida = serializar(j)
        db.session.commit()
        return jsonify(salida), 201
    except (ValueError, ErrorInventario, SQLAlchemyError) as e:
        return error(e)


@jornadas.post('/jornada/cerrar')
@roles_requeridos(*ROLES)
def cerrar():
    try:
        d = datos()
        j = exigir_jornada()
        if type(d.get('jornada_id')) is not int or d['jornada_id'] != j.id:
            raise ValueError('La jornada cambio. Actualiza la pantalla')
        j.efectivo_real = dinero(d.get('efectivo_real'))
        r = resumen(j)
        if str(d.get('efectivo_esperado')) != r['efectivo_esperado']:
            raise ValueError('El cuadre cambio. Actualiza antes de cerrar')
        j.cerrado_por = current_user.id
        j.cierre = datetime.now(timezone.utc)
        j.resumen = r
        salida = serializar(j)
        db.session.commit()
        return jsonify(salida)
    except (ValueError, ErrorInventario, SQLAlchemyError) as e:
        return error(e)


@jornadas.get('/cierres')
@roles_requeridos(*ROLES)
def cierres():
    try:
        d = date.fromisoformat(request.args.get('fecha', datetime.now(GT).date().isoformat()))
        inicio = datetime.combine(d, time.min, GT)
        fin = inicio + timedelta(days=1)
        q = select(Jornada).where(Jornada.cierre >= inicio, Jornada.cierre < fin).order_by(Jornada.cierre.desc())
        return jsonify([serializar(j) for j in db.session.scalars(q)])
    except (ValueError, OverflowError):
        return jsonify(error='Fecha invalida'), 400


@jornadas.get('/clientes')
@roles_requeridos(*ROLES)
def clientes():
    return jsonify([dict(id=c.id,nombre=c.nombre,telefono=c.telefono,saldo=str(saldo(c))) for c in db.session.scalars(select(Cliente).order_by(Cliente.nombre))])


@jornadas.post('/clientes')
@roles_requeridos(*ROLES)
def nuevo_cliente():
    try:
        d = datos()
        bloquear_jornada()
        n = texto(d,'nombre',150)
        if db.session.scalar(select(Cliente).where(func.lower(Cliente.nombre)==n.lower())):
            raise ValueError('Ya existe un cliente con ese nombre')
        c = Cliente(nombre=n, telefono=texto(d,'telefono',25,False), saldo_inicial=dinero(d.get('saldo_inicial',0)))
        db.session.add(c)
        db.session.flush()
        salida = dict(id=c.id,nombre=c.nombre,telefono=c.telefono,saldo=str(c.saldo_inicial))
        db.session.commit()
        return jsonify(salida),201
    except (ValueError, SQLAlchemyError) as e:
        return error(e)


@jornadas.get('/clientes/<int:cid>')
@roles_requeridos(*ROLES)
def detalle_cliente(cid):
    c = db.session.get(Cliente,cid)
    if not c:
        return jsonify(error='Cliente no encontrado'),404
    movimientos = [dict(fecha=v.fecha.isoformat(),tipo='Fiado',monto=str(v.total)) for v in db.session.scalars(select(Venta).where(Venta.cliente_id==cid, Venta.estado=='registrada'))]
    movimientos += [dict(fecha=a.fecha.isoformat(),tipo='Abono · '+a.metodo_pago,monto=str(a.monto)) for a in db.session.scalars(select(Abono).where(Abono.cliente_id==cid))]
    return jsonify(nombre=c.nombre,saldo=str(saldo(c)),saldo_inicial=str(c.saldo_inicial),movimientos=sorted(movimientos,key=lambda x:x['fecha'],reverse=True))


@jornadas.post('/abonos')
@roles_requeridos(*ROLES)
def abonar():
    try:
        j = exigir_jornada()
        d = datos(); cid = d.get('cliente_id')
        c = db.session.get(Cliente,cid) if type(cid) is int and 0 < cid <= 2147483647 else None
        if not c:
            raise ValueError('Cliente invalido')
        m = dinero(d.get('monto'),True)
        if m > saldo(c):
            raise ValueError('El abono excede la deuda')
        db.session.add(Abono(cliente_id=c.id,jornada_id=j.id,usuario_id=current_user.id,monto=m,metodo_pago=metodo_pago(d)))
        db.session.commit()
        return jsonify(mensaje='Abono registrado'),201
    except (ValueError, ErrorInventario, SQLAlchemyError) as e:
        return error(e)


@jornadas.get('/gastos')
@roles_requeridos(*ROLES)
def gastos():
    return jsonify([dict(id=g.id,concepto=g.concepto,categoria=g.categoria,metodo_pago=g.metodo_pago,monto=str(g.monto),fecha=g.fecha.isoformat(),anulado=g.anulado,jornada_id=g.jornada_id,usuario=nombre(g.usuario_id),motivo_anulacion=g.motivo_anulacion) for g in db.session.scalars(select(Gasto).order_by(Gasto.fecha.desc()))])


@jornadas.post('/gastos')
@roles_requeridos(*ROLES)
def gasto():
    try:
        j=exigir_jornada(); d=datos()
        g=Gasto(jornada_id=j.id,usuario_id=current_user.id,concepto=texto(d,'concepto',150),categoria=texto(d,'categoria',50),monto=dinero(d.get('monto'),True),metodo_pago=metodo_pago(d))
        db.session.add(g); db.session.commit()
        return jsonify(mensaje='Gasto registrado'),201
    except (ValueError, ErrorInventario, SQLAlchemyError) as e:
        return error(e)


@jornadas.patch('/gastos/<int:gid>/anular')
@roles_requeridos('administrador')
def anular_gasto(gid):
    try:
        j=exigir_jornada(); d=datos(); g=db.session.get(Gasto,gid)
        if not g or g.anulado or g.jornada_id!=j.id:
            raise ValueError('Gasto no disponible para anular')
        g.anulado=True; g.motivo_anulacion=texto(d,'motivo',250)
        db.session.commit(); return jsonify(mensaje='Gasto anulado')
    except (ValueError, ErrorInventario, SQLAlchemyError) as e:
        return error(e)


@jornadas.get('/exportar/<formato>')
@roles_requeridos('administrador')
def exportar(formato):
    from flask import Response, send_file
    from io import BytesIO
    import json
    tablas = {'categorias':Categoria,'productos':Producto,'proveedores':Proveedor,'ventas':Venta,'detalle_ventas':DetalleVenta,'compras':Compra,'detalle_compras':DetalleCompra,'autoconsumos':Autoconsumo,'movimientos_inventario':MovimientoInventario,'jornadas':Jornada,'clientes':Cliente,'abonos':Abono,'gastos':Gasto,'usuarios':Usuario}
    solicitadas = request.args.get('tablas','').split(',') if request.args.get('tablas') else list(tablas)
    if not solicitadas or not set(solicitadas)<=set(tablas):
        return jsonify(error='Seleccion invalida'),400
    def convertir(v):
        return v.isoformat() if isinstance(v,datetime) else v if v is None or isinstance(v,(str,int,bool,float,dict)) else str(v)
    resultado={}
    for t in solicitadas:
        modelo=tablas[t]
        cols=[c.name for c in modelo.__table__.columns if c.name not in ('password_hash','solicitud_hash','solicitud_id')]
        resultado[t]=[{k:convertir(getattr(r,k)) for k in cols} for r in db.session.scalars(select(modelo).order_by(modelo.id))]
    if formato=='json':
        return Response(json.dumps({'tablas':resultado,'fecha':datetime.now(GT).isoformat()},ensure_ascii=False),mimetype='application/json',headers={'Content-Disposition':'attachment; filename=Angelito-registros.json','Cache-Control':'no-store'})
    if formato=='xlsx':
        try:
            from openpyxl import Workbook
        except ImportError:
            return jsonify(error='Instala openpyxl para exportar Excel'),503
        wb=Workbook();wb.remove(wb.active)
        for t,rows in resultado.items():
            ws=wb.create_sheet(t);cols=[c.name for c in tablas[t].__table__.columns if c.name not in ('password_hash','solicitud_hash','solicitud_id')];ws.append(cols);ws.freeze_panes='A2'
            for row in rows:
                vals=[json.dumps(row[k],ensure_ascii=False) if isinstance(row[k],dict) else row[k] for k in cols]
                ws.append(vals)
                for cell in ws[ws.max_row]:
                    if isinstance(cell.value,str): cell.data_type='s'
            ws.auto_filter.ref=ws.dimensions
        b=BytesIO();wb.save(b);b.seek(0)
        return send_file(b,as_attachment=True,download_name='Angelito-registros.xlsx',mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',max_age=0)
    return jsonify(error='Formato invalido'),400


@jornadas.get('/auditoria')
@roles_requeridos('administrador')
def auditoria():
    from models import Auditoria
    pagina = request.args.get('pagina', 1, type=int)
    if not 1 <= pagina <= 100000:
        return jsonify(error='Página inválida'),400
    registros = db.session.scalars(select(Auditoria).order_by(Auditoria.id.desc()).offset((pagina-1)*50).limit(51)).all()
    return jsonify(registros=[dict(id=a.id,fecha=a.fecha.isoformat(),usuario=nombre(a.usuario_id),tabla=a.tabla,registro_id=a.registro_id,accion=a.accion,cambios=a.cambios) for a in registros[:50]], siguiente=len(registros)>50)
