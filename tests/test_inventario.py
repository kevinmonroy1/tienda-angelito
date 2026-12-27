from getpass import getpass
from uuid import uuid4
from datetime import datetime
from zoneinfo import ZoneInfo
from sqlalchemy import delete, select, func
from app import app
from extensions import db
from models import Categoria, Producto, Usuario, MovimientoInventario


def probar_inventario():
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

            respuesta = cliente.post(
                "/api/categorias",
                json={"nombre": f"Categoria {identificador}"},
                headers=headers
            )

            assert respuesta.status_code == 201
            categoria_id = respuesta.json["id"]

            respuesta = cliente.post(
                "/api/productos",
                json={
                    "codigo": f"TEST-{identificador}",
                    "nombre": "Producto temporal",
                    "precio_compra": "5.50",
                    "precio_venta": "8.00",
                    "categoria_id": categoria_id
                },
                headers=headers
            )

            assert respuesta.status_code == 201
            producto_id = respuesta.json["id"]

            # Registramos las existencias iniciales
            datos = {
                "producto_id": producto_id,
                "tipo": "ajuste_entrada",
                "cantidad": 50,
                "motivo": "Inventario inicial"
            }

            respuesta = cliente.post(
                "/api/inventario/ajustes",
                json=datos,
                headers=headers
            )

            assert respuesta.status_code == 201, respuesta.get_json()
            assert respuesta.json["stock_anterior"] == 0
            assert respuesta.json["stock_nuevo"] == 50

            entrada_id = respuesta.json["id"]

            print("[OK] Ajuste de entrada registrado")

            respuesta = cliente.post(
                "/api/inventario/ajustes",
                json={
                    **datos,
                    "tipo": "ajuste_salida",
                    "cantidad": 3,
                    "motivo": "Productos dañados"
                },
                headers=headers
            )

            assert respuesta.status_code == 201
            assert respuesta.json["stock_anterior"] == 50
            assert respuesta.json["stock_nuevo"] == 47

            salida_id = respuesta.json["id"]

            print("[OK] Ajuste de salida registrado")

            producto = cliente.get(
                f"/api/productos/{producto_id}"
            ).json

            assert producto["stock"] == 47
            print("[OK] Existencias actualizadas correctamente")

            # Comprobamos las validaciones de los ajustes
            respuesta = cliente.post(
                "/api/inventario/ajustes",
                json={
                    **datos,
                    "tipo": "ajuste_salida",
                    "cantidad": 100
                },
                headers=headers
            )

            assert respuesta.status_code == 400
            print("[OK] Ajuste con stock insuficiente rechazado")

            respuesta = cliente.post(
                "/api/inventario/ajustes",
                json={**datos, "motivo": ""},
                headers=headers
            )

            assert respuesta.status_code == 400
            print("[OK] Motivo obligatorio verificado")

            respuesta = cliente.post(
                "/api/inventario/ajustes",
                json={**datos, "cantidad": -5},
                headers=headers
            )

            assert respuesta.status_code == 400
            print("[OK] Cantidad negativa rechazada")

            respuesta = cliente.post(
                "/api/inventario/ajustes",
                json={**datos, "tipo": "venta"},
                headers=headers
            )

            assert respuesta.status_code == 400
            print("[OK] Tipo de ajuste invalido rechazado")

            producto = cliente.get(
                f"/api/productos/{producto_id}"
            ).json

            assert producto["stock"] == 47

            with app.app_context():
                total = db.session.scalar(
                    select(func.count(MovimientoInventario.id))
                    .where(
                        MovimientoInventario.producto_id == producto_id
                    )
                )

                assert total == 2

            print("[OK] Inventario sin movimientos invalidos")

            ruta = "/api/inventario/movimientos"

            respuesta = cliente.get(
                f"{ruta}?producto_id={producto_id}"
            )

            assert respuesta.status_code == 200
            assert respuesta.json["total"] == 2

            print("[OK] Historial de movimientos correcto")

            respuesta = cliente.get(
                f"{ruta}?producto_id={producto_id}&tipo=ajuste_salida"
            )

            assert respuesta.status_code == 200
            assert respuesta.json["total"] == 1
            assert respuesta.json["movimientos"][0]["id"] == salida_id

            print("[OK] Filtro por tipo de movimiento")

            hoy = datetime.now(
                ZoneInfo("America/Guatemala")
            ).date().isoformat()

            respuesta = cliente.get(
                f"{ruta}?producto_id={producto_id}&desde={hoy}&hasta={hoy}"
            )

            assert respuesta.status_code == 200
            assert respuesta.json["total"] == 2

            print("[OK] Filtro por fechas")

            respuesta = cliente.get(
                f"{ruta}?producto_id={producto_id}&limite=1&pagina=1"
            )

            assert respuesta.status_code == 200
            assert respuesta.json["paginas"] == 2
            assert len(respuesta.json["movimientos"]) == 1
            assert respuesta.json["movimientos"][0]["id"] == salida_id

            respuesta = cliente.get(
                f"{ruta}?producto_id={producto_id}&limite=1&pagina=2"
            )

            assert respuesta.status_code == 200
            assert respuesta.json["movimientos"][0]["id"] == entrada_id

            print("[OK] Paginacion funcionando")

            respuesta = cliente.get(f"{ruta}/{entrada_id}")

            assert respuesta.status_code == 200
            assert respuesta.json["cantidad"] == 50
            assert respuesta.json["fecha"].endswith("-06:00")

            print("[OK] Consulta individual y horario de Guatemala")

            usuario_id = respuesta.json["usuario_id"]

            respuesta = cliente.get(
                f"{ruta}?producto_id={producto_id}&usuario_id={usuario_id}"
            )

            assert respuesta.status_code == 200
            assert respuesta.json["total"] == 2

            print("[OK] Filtro por usuario")

            respuesta = cliente.get(
                f"{ruta}?desde=fecha-invalida"
            )

            assert respuesta.status_code == 400
            print("[OK] Fechas invalidas rechazadas")

            respuesta = cliente.get(f"{ruta}?limite=0")

            assert respuesta.status_code == 400
            print("[OK] Paginacion invalida rechazada")

        # Verificamos que el vendedor no tenga acceso al Kardex
        username = f"vendedor_{identificador}"
        password_prueba = uuid4().hex

        with app.app_context():
            vendedor = Usuario(
                nombre="Vendedor temporal",
                username=username,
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
                    "username": username,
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
                "/api/inventario/movimientos"
            )

            assert respuesta.status_code == 403
            print("[OK] Kardex restringido al administrador")

            respuesta = cliente.post(
                "/api/inventario/ajustes",
                json=datos,
                headers=headers
            )

            assert respuesta.status_code == 403
            print("[OK] Vendedor no puede ajustar inventario")

    finally:

        # Eliminamos los registros temporales de la prueba
        with app.app_context():

            if producto_id is not None:
                db.session.execute(
                    delete(MovimientoInventario).where(
                        MovimientoInventario.producto_id == producto_id
                    )
                )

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
    probar_inventario()
