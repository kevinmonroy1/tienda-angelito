from functools import wraps
from flask import jsonify
from flask_login import current_user, login_required


def roles_requeridos(*roles):

    def decorador(funcion):

        @wraps(funcion)
        @login_required
        def verificar(*args, **kwargs):

            # Comprobamos que el usuario tenga los permisos necesarios
            if current_user.rol not in roles:
                return jsonify({
                    "error": "No tiene permisos para realizar esta accion"
                }), 403

            return funcion(*args, **kwargs)

        return verificar

    return decorador
