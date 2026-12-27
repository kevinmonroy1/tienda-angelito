from datetime import datetime, timezone
from extensions import db


class Auditoria(db.Model):
    __tablename__ = 'auditoria'
    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'))
    tabla = db.Column(db.String(60), nullable=False)
    registro_id = db.Column(db.Integer)
    accion = db.Column(db.String(15), nullable=False)
    cambios = db.Column(db.JSON, nullable=False)
