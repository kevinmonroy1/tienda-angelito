from flask import Blueprint, render_template, redirect, url_for
from flask_login import current_user

web = Blueprint("web", __name__)


@web.get("/login")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("web.dashboard"))

    return render_template("login.html")


@web.get("/dashboard")
def dashboard():
    if not current_user.is_authenticated:
        return redirect(url_for("web.login"))

    return render_template("inicio.html", pagina="inicio")


@web.get("/punto-de-venta")
def punto_de_venta():
    if not current_user.is_authenticated:
        return redirect(url_for("web.login"))

    if current_user.rol not in ("administrador", "vendedor"):
        return redirect(url_for("web.dashboard"))

    return render_template("punto_venta.html")


@web.get('/gestion/<modulo>')
def modulo_gestion(modulo):
    from flask import abort

    if not current_user.is_authenticated:
        return redirect(url_for('web.login'))

    if modulo in ('fiados', 'gastos', 'cierres', 'ajustes'):
        return render_template('inicio.html', pagina=modulo)

    comunes = {
        'productos', 'ventas', 'autoconsumos'
    }

    admin = {
        'categorias', 'proveedores', 'compras',
        'inventario', 'reportes', 'usuarios'
    }

    if modulo not in comunes | admin:
        abort(404)

    if modulo in admin and current_user.rol != 'administrador':
        abort(403)

    return render_template('gestion.html', modulo=modulo)

@web.get('/estadisticas')
def estadisticas():
    from flask import abort
    if not current_user.is_authenticated:
        return redirect(url_for('web.login'))
    if current_user.rol != 'administrador':
        abort(403)
    return render_template('dashboard.html')


@web.get('/comprobante/<int:venta_id>')
def comprobante(venta_id):
    from flask import abort, make_response
    from extensions import db
    from models import Venta
    if not current_user.is_authenticated:
        return redirect(url_for('web.login'))
    v = db.session.get(Venta, venta_id)
    if not v or (current_user.rol != 'administrador' and v.usuario_id != current_user.id):
        abort(404)
    from zoneinfo import ZoneInfo
    r = make_response(render_template('comprobante.html', venta=v, fecha_local=v.fecha.astimezone(ZoneInfo('America/Guatemala'))))
    r.headers['Cache-Control'] = 'no-store'
    return r
