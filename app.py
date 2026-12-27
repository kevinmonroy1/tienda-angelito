
from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from sqlalchemy import text
from config import Config

app = Flask(__name__)
app.config.from_object(Config)

db = SQLAlchemy(app)
migrate = Migrate(app, db)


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
        app.logger.exception("Error de conexión")

        return jsonify({
            "servidor": "Activo",
            "base_de_datos": "Error de conexion"
        }), 503


if __name__ == "__main__":
    app.run(debug=True)
