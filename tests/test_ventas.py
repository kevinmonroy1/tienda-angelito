from getpass import getpass
from uuid import uuid4
from sqlalchemy import select, delete, func
from app import app
from extensions import db
from models import (
    Categoria, Producto, Proveedor, Usuario,
    Compra, DetalleCompra, Venta, DetalleVenta,
    MovimientoInventario
)


def probar_ventas():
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

            # Preparamos los registros para probar las ventas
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
                            "cantidad": 50,
                            "costo_unitario": "5.50"
                        }
                    ]
                },
                headers=headers
            )

            assert respuesta.status_code == 201
            print("[OK] Inventario inicial de 50 unidades")

            datos_venta = {
                "metodo_pago": "efectivo",
                "detalles": [
                    {
                        "producto_id": producto_id,
                        "cantidad": 8
                    }
                ]
            }

            respuesta = cliente.post(
                "/api/ventas",
                json=datos_venta,
                headers=headers
            )

            assert respuesta.status_code == 201, respuesta.get_json()
            venta_id = respuesta.json["id"]

            print("[OK] Venta registrada")

            assert respuesta.json["total"] == "64.00"
            print("[OK] Total de venta correcto")

            assert respuesta.json["ganancia_total"] == "20.00"
            print("[OK] Ganancia bruta correcta")

            producto = cliente.get(
                f"/api/productos/{producto_id}"
            ).json

            assert producto["stock"] == 42
            print("[OK] Inventario descontado automaticamente")

            with app.app_context():
                movimiento = db.session.scalar(
                    select(MovimientoInventario).where(
                        MovimientoInventario.producto_id == producto_id,
                        MovimientoInventario.tipo == "venta",
                        MovimientoInventario.referencia_id == venta_id
                    )
                )

                assert movimiento is not None
                assert movimiento.stock_anterior == 50
                assert movimiento.stock_nuevo == 42

            print("[OK] Venta registrada en Kardex")

            # Intentamos vender mas unidades de las disponibles
            respuesta = cliente.post(
                "/api/ventas",
                json={
                    "metodo_pago": "efectivo",
                    "detalles": [
                        {
                            "producto_id": producto_id,
                            "cantidad": 100
                        }
                    ]
                },
                headers=headers
            )

            assert respuesta.status_code == 400
            print("[OK] Venta con stock insuficiente rechazada")

            producto = cliente.get(
                f"/api/productos/{producto_id}"
            ).json

            assert producto["stock"] == 42

            with app.app_context():
                cantidad_ventas = db.session.scalar(
                    select(func.count(DetalleVenta.id)).where(
                        DetalleVenta.producto_id == producto_id
                    )
                )

                assert cantidad_ventas == 1

            print("[OK] Transaccion invalida revertida")


            respuesta = cliente.patch(
                f"/api/ventas/{venta_id}/anular",
                headers=headers
            )

            assert respuesta.status_code == 200
            assert respuesta.json["venta"]["estado"] == "anulada"

            print("[OK] Venta anulada correctamente")

            producto = cliente.get(
                f"/api/productos/{producto_id}"
            ).json

            assert producto["stock"] == 50
            print("[OK] Existencias recuperadas")

            respuesta = cliente.patch(
                f"/api/ventas/{venta_id}/anular",
                headers=headers
            )

            assert respuesta.status_code == 409
            print("[OK] Anulacion duplicada rechazada")

            with app.app_context():
                movimiento = db.session.scalar(
                    select(MovimientoInventario).where(
                        MovimientoInventario.producto_id == producto_id,
                        MovimientoInventario.tipo == "anulacion_venta",
                        MovimientoInventario.referencia_id == venta_id
                    )
                )

                assert movimiento is not None
                assert movimiento.stock_anterior == 42
                assert movimiento.stock_nuevo == 50

            print("[OK] Anulacion registrada en Kardex")

        # Verificamos los permisos de un vendedor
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
                "/api/ventas",
                json=datos_venta,
                headers=headers
            )

            assert respuesta.status_code == 201
            venta_vendedor_id = respuesta.json["id"]

            print("[OK] Vendedor puede registrar ventas")

            assert "ganancia_total" not in respuesta.json
            assert "costo_unitario" not in respuesta.json["detalles"][0]
            assert "ganancia" not in respuesta.json["detalles"][0]

            print("[OK] Costos y ganancias protegidos")

            respuesta = cliente.get(f"/api/ventas/{venta_id}")

            assert respuesta.status_code == 404
            print("[OK] Ventas de otros usuarios protegidas")

            respuesta = cliente.get("/api/ventas")

            assert respuesta.status_code == 200
            assert {v["id"] for v in respuesta.json} == {venta_vendedor_id}

            print("[OK] Vendedor consulta solamente sus ventas")

            respuesta = cliente.patch(
                f"/api/ventas/{venta_vendedor_id}/anular",
                headers=headers
            )

            assert respuesta.status_code == 403
            print("[OK] Vendedor no puede anular ventas")

    finally:

        # Eliminamos solamente los registros temporales
        with app.app_context():

            if producto_id is not None:
                db.session.execute(
                    delete(MovimientoInventario).where(
                        MovimientoInventario.producto_id == producto_id
                    )
                )

                ventas_ids = db.session.scalars(
                    select(DetalleVenta.venta_id).where(
                        DetalleVenta.producto_id == producto_id
                    )
                ).all()

                db.session.execute(
                    delete(DetalleVenta).where(
                        DetalleVenta.venta_id.in_(ventas_ids)
                    )
                )

                db.session.execute(
                    delete(Venta).where(
                        Venta.id.in_(ventas_ids)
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
    probar_ventas()

