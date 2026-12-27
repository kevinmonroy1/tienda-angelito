from flask import Flask, jsonify
from sqlalchemy import text
from config import Config
from extensions import db, migrate, login_manager, csrf, limiter
from models import Usuario
from routes.auth import auth
from routes.categorias import categorias
from routes.productos import productos
from routes.proveedores import proveedores
from routes.compras import compras
from routes.ventas import ventas
from routes.autoconsumos import autoconsumos
from routes.inventario import inventario
from routes.reportes import reportes
from routes.web import web
from routes.usuarios import usuarios
from routes.jornadas import jornadas
from commands import registrar_comandos
import services.auditoria

app = Flask(__name__)
app.config.from_object(Config)

# Inicializamos las extensiones del sistema
db.init_app(app)
migrate.init_app(app, db)
login_manager.init_app(app)
csrf.init_app(app)
limiter.init_app(app)

app.register_blueprint(auth)
app.register_blueprint(categorias)
app.register_blueprint(productos)
app.register_blueprint(proveedores)
app.register_blueprint(compras)
app.register_blueprint(ventas)
app.register_blueprint(autoconsumos)
app.register_blueprint(inventario)
app.register_blueprint(reportes)
app.register_blueprint(web)
app.register_blueprint(usuarios)
app.register_blueprint(jornadas)
registrar_comandos(app)


@login_manager.user_loader
def cargar_usuario(usuario_id):
    try:
        usuario = db.session.get(Usuario, int(usuario_id))
        return usuario if usuario and usuario.activo else None
    except (ValueError, TypeError):
        return None


@login_manager.unauthorized_handler
def acceso_no_autorizado():
    return jsonify({"error": "Debe iniciar sesion"}), 401


@app.route("/")
def index():
    return jsonify({
        "sistema": "Tienda Angelito",
        "version": "1.0.0",
        "estado": "Activo",
        "desarrollador": "Kevin Monroy"
    })


@app.route("/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))

        return jsonify({
            "servidor": "Activo",
            "base_de_datos": "Conectada"
        })

    except Exception:
        db.session.rollback()
        app.logger.exception("Error de conexion")

        return jsonify({
            "servidor": "Activo",
            "base_de_datos": "Error de conexion"
        }), 503


if __name__ == "__main__":
    app.run(debug=True)










