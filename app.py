from flask import Flask, jsonify
from sqlalchemy import text
from config import Config
from extensions import db, migrate, login_manager

app = Flask(__name__)
app.config.from_object(Config)

# Conectamos las extensiones con nuestra aplicacion
db.init_app(app)
migrate.init_app(app, db)
login_manager.init_app(app)

# Importamos los modelos para registrar las tablas
from models import Categoria, Producto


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
