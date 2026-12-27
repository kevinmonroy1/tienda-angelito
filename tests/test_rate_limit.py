from app import app


def probar_limite():
    with app.test_client() as cliente:
        respuesta = cliente.get("/auth/csrf")
        assert respuesta.status_code == 200
        token = respuesta.json["csrf_token"]

        # Simulamos varios intentos con credenciales incorrectas
        for intento in range(1, 7):
            respuesta = cliente.post(
                "/auth/login",
                json={
                    "username": "usuario_prueba_inexistente",
                    "password": "password_incorrecta"
                },
                headers={"X-CSRFToken": token}
            )

            esperado = 401 if intento <= 5 else 429

            assert respuesta.status_code == esperado, (
                f"Intento {intento}: se esperaba {esperado}, "
                f"pero se obtuvo {respuesta.status_code}"
            )

            print(f"[OK] Intento {intento}: {respuesta.status_code}")

        print("\nLimite de acceso funcionando correctamente.")


if __name__ == "__main__":
    probar_limite()
