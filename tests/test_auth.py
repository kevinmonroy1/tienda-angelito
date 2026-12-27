from getpass import getpass
from app import app


def probar_autenticacion():
    password = getpass("Contraseña del administrador: ")

    with app.test_client() as cliente:

        # Verificamos que no se pueda acceder sin iniciar sesion
        respuesta = cliente.get("/auth/me")
        assert respuesta.status_code == 401
        print("[OK] Acceso privado protegido")

        respuesta = cliente.get("/auth/csrf")
        assert respuesta.status_code == 200
        token = respuesta.json["csrf_token"]
        print("[OK] Token CSRF generado")

        # Comprobamos que no se acepten peticiones sin token
        respuesta = cliente.post("/auth/login", json={
            "username": "admin",
            "password": password
        })

        assert respuesta.status_code == 400
        print("[OK] Proteccion CSRF activa")

        respuesta = cliente.post(
            "/auth/login",
            json={
                "username": "admin",
                "password": "contraseña_incorrecta"
            },
            headers={"X-CSRFToken": token}
        )

        assert respuesta.status_code == 401
        print("[OK] Credenciales incorrectas rechazadas")

        # Probamos el inicio de sesion con el administrador
        respuesta = cliente.post(
            "/auth/login",
            json={
                "username": "admin",
                "password": password
            },
            headers={"X-CSRFToken": token}
        )

        assert respuesta.status_code == 200
        token = respuesta.json["csrf_token"]
        print("[OK] Inicio de sesion correcto")

        respuesta = cliente.get("/auth/me")
        assert respuesta.status_code == 200
        assert respuesta.json["rol"] == "administrador"
        print("[OK] Rol de administrador verificado")

        respuesta = cliente.post(
            "/auth/logout",
            headers={"X-CSRFToken": token}
        )

        assert respuesta.status_code == 200
        print("[OK] Cierre de sesion correcto")

        respuesta = cliente.get("/auth/me")
        assert respuesta.status_code == 401
        print("[OK] Sesion finalizada correctamente")

    print("\nTodas las pruebas fueron exitosas.")


if __name__ == "__main__":
    probar_autenticacion()
