from flask import Blueprint, request, jsonify, session
from flask_login import login_user, logout_user, login_required, current_user
from flask_wtf.csrf import generate_csrf
from sqlalchemy import select
from extensions import db, limiter
from models.usuario import Usuario

auth = Blueprint("auth", __name__, url_prefix="/auth")


@auth.get("/csrf")
def obtener_csrf():
    return jsonify({"csrf_token": generate_csrf()})


@auth.post("/login")
@limiter.limit("5 per minute")
def login():
    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return jsonify({"error": "Datos invalidos"}), 400

    username = datos.get("username")
    password = datos.get("password")

    if not isinstance(username, str) or not isinstance(password, str):
        return jsonify({"error": "Credenciales invalidas"}), 400

    username = username.strip().lower()

    if not username or not password:
        return jsonify({"error": "Complete todos los campos"}), 400

    usuario = db.session.scalar(
        select(Usuario).where(Usuario.username == username)
    )

    # Verificamos las credenciales y el estado del usuario
    if not usuario or not usuario.activo or not usuario.verificar_password(password):
        return jsonify({"error": "Credenciales incorrectas"}), 401

    session.clear()
    login_user(usuario)
    session.permanent = True

    return jsonify({
        "mensaje": "Sesion iniciada correctamente",
        "usuario": usuario.nombre,
        "rol": usuario.rol,
        "csrf_token": generate_csrf()
    })


@auth.post("/logout")
@login_required
def logout():
    logout_user()
    session.clear()

    return jsonify({"mensaje": "Sesion cerrada correctamente"})


@auth.get("/me")
@login_required
def perfil():
    return jsonify({
        "id": current_user.id,
        "nombre": current_user.nombre,
        "username": current_user.username,
        "rol": current_user.rol
    })



@auth.post('/password')
@login_required
@limiter.limit('5 per minute')
def cambiar_password():
    datos=request.get_json(silent=True)
    if not isinstance(datos,dict):
        return jsonify(error='Datos invalidos'),400
    actual,nueva=datos.get('actual'),datos.get('nueva')
    if not isinstance(actual,str) or not isinstance(nueva,str) or not 1<=len(nueva)<=128:
        return jsonify(error='La nueva contraseña debe tener de 1 a 128 caracteres'),400
    if not current_user.verificar_password(actual):
        return jsonify(error='Contraseña actual incorrecta'),400
    current_user.establecer_password(nueva)
    db.session.commit()
    return jsonify(mensaje='Contraseña actualizada')
