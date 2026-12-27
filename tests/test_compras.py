from getpass import getpass
from uuid import uuid4
from sqlalchemy import select, delete, func
from app import app
from extensions import db
from models import (
    Categoria, Producto, Proveedor,
    Compra, DetalleCompra, MovimientoInventario
)


def probar_compras():
    password = getpass("Contraseña del administrador: ")
    identificador = uuid4().hex[:8]

    categoria_id = None
    proveedor_id = None
    producto_id = None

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

            # Creamos los registros necesarios para las pruebas
            respuesta = cliente.post(
                "/api/categorias",
                json={
                    "nombre": f"Categoria {identificador}"
                },
                headers=headers
            )

            assert respuesta.status_code == 201
            categoria_id = respuesta.json["id"]

            respuesta = cliente.post(
                "/api/proveedores",
                json={
                    "nombre": f"Proveedor {identificador}",
                    "telefono": "00000000"
                },
                headers=headers
            )

            assert respuesta.status_code == 201
            proveedor_id = respuesta.json["id"]
            print("[OK] Proveedor registrado")

            respuesta = cliente.post(
                "/api/productos",
                json={
                    "codigo": f"TEST-{identificador}",
                    "nombre": "Producto temporal",
                    "precio_compra": "5.00",
                    "precio_venta": "8.00",
                    "categoria_id": categoria_id
                },
                headers=headers
            )

            assert respuesta.status_code == 201
            producto_id = respuesta.json["id"]
            assert respuesta.json["stock"] == 0
            print("[OK] Producto creado sin existencias")

            datos_compra = {
                "proveedor_id": proveedor_id,
                "numero_factura": f"FAC-{identificador}",
                "detalles": [
                    {
                        "producto_id": producto_id,
                        "cantidad": 30,
                        "costo_unitario": "5.50"
                    }
                ]
            }

            respuesta = cliente.post(
                "/api/compras",
                json=datos_compra,
                headers=headers
            )

            assert respuesta.status_code == 201, respuesta.get_json()
            compra_id = respuesta.json["id"]
            assert respuesta.json["total"] == "165.00"
            print("[OK] Compra registrada")
            print("[OK] Total de compra correcto")

            producto = cliente.get(
                f"/api/productos/{producto_id}"
            ).json

            assert producto["stock"] == 30
            assert producto["precio_compra"] == "5.50"
            print("[OK] Inventario actualizado automaticamente")
            print("[OK] Costo de compra actualizado")

            with app.app_context():
                movimiento = db.session.scalar(
                    select(MovimientoInventario).where(
                        MovimientoInventario.producto_id == producto_id,
                        MovimientoInventario.tipo == "compra",
                        MovimientoInventario.referencia_id == compra_id
                    )
                )

                assert movimiento is not None
                assert movimiento.stock_anterior == 0
                assert movimiento.stock_nuevo == 30
                assert movimiento.cantidad == 30

            print("[OK] Movimiento registrado en Kardex")

            # Buscamos un ID inexistente posterior al producto creado
            with app.app_context():
                producto_inexistente = db.session.scalar(
                    select(func.max(Producto.id))
                ) + 1

            compra_invalida = {
                "proveedor_id": proveedor_id,
                "detalles": [
                    {
                        "producto_id": producto_id,
                        "cantidad": 10,
                        "costo_unitario": "6.00"
                    },
                    {
                        "producto_id": producto_inexistente,
                        "cantidad": 5,
                        "costo_unitario": "4.00"
                    }
                ]
            }

            respuesta = cliente.post(
                "/api/compras",
                json=compra_invalida,
                headers=headers
            )

            assert respuesta.status_code == 400
            print("[OK] Compra invalida rechazada")

            producto = cliente.get(
                f"/api/productos/{producto_id}"
            ).json

            assert producto["stock"] == 30
            assert producto["precio_compra"] == "5.50"

            with app.app_context():
                compras = db.session.scalar(
                    select(func.count(Compra.id)).where(
                        Compra.proveedor_id == proveedor_id
                    )
                )

                movimientos = db.session.scalar(
                    select(func.count(MovimientoInventario.id)).where(
                        MovimientoInventario.producto_id == producto_id
                    )
                )

                assert compras == 1
                assert movimientos == 1

            print("[OK] Transaccion revertida correctamente")

            respuesta = cliente.patch(
                f"/api/compras/{compra_id}/anular",
                headers=headers
            )

            assert respuesta.status_code == 200
            assert respuesta.json["compra"]["estado"] == "anulada"
            print("[OK] Compra anulada correctamente")

            producto = cliente.get(
                f"/api/productos/{producto_id}"
            ).json

            assert producto["stock"] == 0
            print("[OK] Existencias revertidas")

            respuesta = cliente.patch(
                f"/api/compras/{compra_id}/anular",
                headers=headers
            )

            assert respuesta.status_code == 409
            print("[OK] Anulacion duplicada rechazada")

            with app.app_context():
                movimiento = db.session.scalar(
                    select(MovimientoInventario).where(
                        MovimientoInventario.producto_id == producto_id,
                        MovimientoInventario.tipo == "anulacion_compra",
                        MovimientoInventario.referencia_id == compra_id
                    )
                )

                assert movimiento is not None
                assert movimiento.stock_anterior == 30
                assert movimiento.stock_nuevo == 0

            print("[OK] Anulacion registrada en Kardex")

    finally:

        # Limpiamos solamente los datos creados durante la prueba
        with app.app_context():

            if producto_id is not None:
                db.session.execute(
                    delete(MovimientoInventario).where(
                        MovimientoInventario.producto_id == producto_id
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
                (Categoria, categoria_id)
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
    probar_compras()
