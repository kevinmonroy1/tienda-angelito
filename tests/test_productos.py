from getpass import getpass
from uuid import uuid4
from app import app
from extensions import db
from models import Categoria, Producto, Usuario
from sqlalchemy import select


def probar_productos():
    password = getpass("Contraseña del administrador: ")
    identificador = uuid4().hex[:8]

    categoria_id = None
    producto_id = None
    vendedor_id = None

    try:
        with app.test_client() as cliente:

            token = cliente.get("/auth/csrf").json["csrf_token"]

            respuesta = cliente.post(
                "/auth/login",
                json={
                    "username": "admin",
                    "password": password
                },
                headers={"X-CSRFToken": token}
            )

            assert respuesta.status_code == 200
            headers = {
                "X-CSRFToken": respuesta.json["csrf_token"]
            }

            print("[OK] Administrador autenticado")

            # Creamos una categoria temporal para las pruebas
            datos_categoria = {
                "nombre": f"Categoria prueba {identificador}",
                "descripcion": "Categoria temporal"
            }

            respuesta = cliente.post(
                "/api/categorias",
                json=datos_categoria,
                headers=headers
            )

            assert respuesta.status_code == 201
            categoria_id = respuesta.json["id"]
            print("[OK] Categoria creada")

            respuesta = cliente.post(
                "/api/categorias",
                json=datos_categoria,
                headers=headers
            )

            assert respuesta.status_code == 409
            print("[OK] Categoria duplicada rechazada")

            datos_producto = {
                "codigo": f"TEST-{identificador}",
                "nombre": "Producto de prueba",
                "descripcion": "Producto temporal",
                "precio_compra": "5.00",
                "precio_venta": "8.00",
                "categoria_id": categoria_id,
                "stock_minimo": 5
            }

            respuesta = cliente.post(
                "/api/productos",
                json=datos_producto,
                headers=headers
            )

            assert respuesta.status_code == 201
            producto_id = respuesta.json["id"]
            assert respuesta.json["stock"] == 0
            print("[OK] Producto creado")

            respuesta = cliente.post(
                "/api/productos",
                json=datos_producto,
                headers=headers
            )

            assert respuesta.status_code == 409
            print("[OK] Codigo duplicado rechazado")

            respuesta = cliente.get(
                f"/api/productos/{producto_id}"
            )

            assert respuesta.status_code == 200
            assert "precio_compra" in respuesta.json
            print("[OK] Consulta de producto y costo")

            respuesta = cliente.get(
                f"/api/productos?buscar=TEST-{identificador}"
            )

            assert respuesta.status_code == 200
            assert any(
                p["id"] == producto_id
                for p in respuesta.json
            )
            print("[OK] Buscador funcionando")

            datos_producto["precio_venta"] = "10.00"

            respuesta = cliente.put(
                f"/api/productos/{producto_id}",
                json=datos_producto,
                headers=headers
            )

            assert respuesta.status_code == 200
            assert respuesta.json["precio_venta"] == "10.00"
            print("[OK] Producto actualizado")

            respuesta = cliente.get(
                "/api/productos?stock_bajo=true"
            )

            assert respuesta.status_code == 200
            assert any(
                p["id"] == producto_id
                for p in respuesta.json
            )
            print("[OK] Alerta de stock bajo")

            respuesta = cliente.delete(
                f"/api/productos/{producto_id}",
                headers=headers
            )

            assert respuesta.status_code == 200
            print("[OK] Producto desactivado")

            respuesta = cliente.patch(
                f"/api/productos/{producto_id}/activar",
                headers=headers
            )

            assert respuesta.status_code == 200
            assert respuesta.json["activo"] is True
            print("[OK] Producto reactivado")

        # Creamos un vendedor temporal para comprobar sus permisos
        usuario_prueba = f"vendedor_{identificador}"
        password_prueba = uuid4().hex

        with app.app_context():
            vendedor = Usuario(
                nombre="Vendedor de prueba",
                username=usuario_prueba,
                rol="vendedor",
                activo=True
            )

            vendedor.establecer_password(password_prueba)
            db.session.add(vendedor)
            db.session.commit()
            vendedor_id = vendedor.id

        with app.test_client() as cliente:

            token = cliente.get("/auth/csrf").json["csrf_token"]

            respuesta = cliente.post(
                "/auth/login",
                json={
                    "username": usuario_prueba,
                    "password": password_prueba
                },
                headers={"X-CSRFToken": token}
            )

            assert respuesta.status_code == 200

            headers = {
                "X-CSRFToken": respuesta.json["csrf_token"]
            }

            print("[OK] Vendedor autenticado")

            respuesta = cliente.get(
                f"/api/productos/{producto_id}"
            )

            assert respuesta.status_code == 200
            assert "precio_compra" not in respuesta.json
            print("[OK] Costos protegidos para vendedores")

            respuesta = cliente.post(
                "/api/productos",
                json=datos_producto,
                headers=headers
            )

            assert respuesta.status_code == 403
            print("[OK] Vendedor no puede crear productos")

            respuesta = cliente.post(
                "/api/categorias",
                json=datos_categoria,
                headers=headers
            )

            assert respuesta.status_code == 403
            print("[OK] Vendedor no puede crear categorias")

    finally:

        # Eliminamos solamente los registros creados en esta prueba
        with app.app_context():
            for modelo, registro_id in (
                (Producto, producto_id),
                (Categoria, categoria_id),
                (Usuario, vendedor_id)
            ):
                if registro_id is not None:
                    registro = db.session.get(modelo, registro_id)

                    if registro:
                        db.session.delete(registro)
                        db.session.flush()

            db.session.commit()

        print("[OK] Datos temporales eliminados")

    print("\nTodas las pruebas fueron exitosas.")


if __name__ == "__main__":
    probar_productos()
