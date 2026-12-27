from getpass import getpass
from uuid import uuid4
from sqlalchemy import select, delete, func
from app import app
from extensions import db
from models import (
    Categoria, Producto, Proveedor, Usuario,
    Compra, DetalleCompra, Venta,
    Autoconsumo, MovimientoInventario
)


def probar_autoconsumo():
    password = getpass("Contraseña del administrador: ")
    identificador = uuid4().hex[:8]

    categoria_id = None
    proveedor_id = None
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

            # Preparamos los registros temporales
            respuesta = cliente.post(
                "/api/categorias",
                json={"nombre": f"Categoria {identificador}"},
                headers=headers
            )

            assert respuesta.status_code == 201
            categoria_id = respuesta.json["id"]

            respuesta = cliente.post(
                "/api/proveedores",
                json={"nombre": f"Proveedor {identificador}"},
                headers=headers
            )

            assert respuesta.status_code == 201
            proveedor_id = respuesta.json["id"]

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

            respuesta = cliente.post(
                "/api/compras",
                json={
                    "proveedor_id": proveedor_id,
                    "detalles": [
                        {
                            "producto_id": producto_id,
                            "cantidad": 25,
                            "costo_unitario": "5.50"
                        }
                    ]
                },
                headers=headers
            )

            assert respuesta.status_code == 201
            print("[OK] Inventario inicial de 25 unidades")

            with app.app_context():
                ventas_antes = db.session.scalar(
                    select(func.count(Venta.id))
                )

            datos = {
                "producto_id": producto_id,
                "cantidad": 12,
                "responsable": "Propietario",
                "motivo": "Consumo personal"
            }

            respuesta = cliente.post(
                "/api/autoconsumos",
                json=datos,
                headers=headers
            )

            assert respuesta.status_code == 201, respuesta.get_json()
            registro_id = respuesta.json["id"]

            print("[OK] Autoconsumo registrado")

            assert respuesta.json["costo_total"] == "66.00"
            print("[OK] Costo de autoconsumo correcto")

            producto = cliente.get(
                f"/api/productos/{producto_id}"
            ).json

            assert producto["stock"] == 13
            print("[OK] Inventario descontado correctamente")

            with app.app_context():
                ventas_despues = db.session.scalar(
                    select(func.count(Venta.id))
                )

                assert ventas_antes == ventas_despues

                movimiento = db.session.scalar(
                    select(MovimientoInventario).where(
                        MovimientoInventario.producto_id == producto_id,
                        MovimientoInventario.tipo == "autoconsumo",
                        MovimientoInventario.referencia_id == registro_id
                    )
                )

                assert movimiento is not None
                assert movimiento.stock_anterior == 25
                assert movimiento.stock_nuevo == 13
                assert movimiento.cantidad == 12

            print("[OK] Autoconsumo no genera ventas")
            print("[OK] Movimiento registrado en Kardex")

            # Verificamos que no se pueda consumir mas del stock disponible
            respuesta = cliente.post(
                "/api/autoconsumos",
                json={**datos, "cantidad": 100},
                headers=headers
            )

            assert respuesta.status_code == 400
            print("[OK] Autoconsumo con stock insuficiente rechazado")

            producto = cliente.get(
                f"/api/productos/{producto_id}"
            ).json

            assert producto["stock"] == 13

            with app.app_context():
                cantidad_registros = db.session.scalar(
                    select(func.count(Autoconsumo.id)).where(
                        Autoconsumo.producto_id == producto_id
                    )
                )

                assert cantidad_registros == 1

            print("[OK] Transaccion invalida revertida")

            respuesta = cliente.post(
                "/api/autoconsumos",
                json={**datos, "cantidad": -1},
                headers=headers
            )

            assert respuesta.status_code == 400
            print("[OK] Cantidad negativa rechazada")

            respuesta = cliente.post(
                "/api/autoconsumos",
                json={**datos, "responsable": ""},
                headers=headers
            )

            assert respuesta.status_code == 400
            print("[OK] Responsable obligatorio verificado")

        # Comprobamos los permisos del vendedor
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

            respuesta = cliente.post(
                "/api/autoconsumos",
                json={
                    "producto_id": producto_id,
                    "cantidad": 2,
                    "responsable": "Empleado",
                    "motivo": "Consumo personal"
                },
                headers=headers
            )

            assert respuesta.status_code == 201
            registro_vendedor_id = respuesta.json["id"]

            print("[OK] Vendedor puede registrar autoconsumo")

            assert "costo_unitario" not in respuesta.json
            assert "costo_total" not in respuesta.json

            print("[OK] Costos protegidos para vendedores")

            respuesta = cliente.get(
                f"/api/autoconsumos/{registro_id}"
            )

            assert respuesta.status_code == 404
            print("[OK] Registros de otros usuarios protegidos")

            respuesta = cliente.get("/api/autoconsumos")

            assert respuesta.status_code == 200
            assert {r["id"] for r in respuesta.json} == {
                registro_vendedor_id
            }

            print("[OK] Vendedor consulta solamente sus registros")

            producto = cliente.get(
                f"/api/productos/{producto_id}"
            ).json

            assert producto["stock"] == 11
            print("[OK] Existencias finales correctas")

    finally:

        # Eliminamos solamente los datos creados en esta prueba
        with app.app_context():

            if producto_id is not None:
                db.session.execute(
                    delete(MovimientoInventario).where(
                        MovimientoInventario.producto_id == producto_id
                    )
                )

                db.session.execute(
                    delete(Autoconsumo).where(
                        Autoconsumo.producto_id == producto_id
                    )
                )

            if proveedor_id is not None:
                compras_ids = select(Compra.id).where(
                    Compra.proveedor_id == proveedor_id
                )

                db.session.execute(
                    delete(DetalleCompra).where(
                        DetalleCompra.compra_id.in_(compras_ids)
                    )
                )

                db.session.execute(
                    delete(Compra).where(
                        Compra.proveedor_id == proveedor_id
                    )
                )

            for modelo, registro_id in (
                (Producto, producto_id),
                (Proveedor, proveedor_id),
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
    probar_autoconsumo()
