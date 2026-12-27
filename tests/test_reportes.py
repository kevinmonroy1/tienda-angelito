from getpass import getpass
from uuid import uuid4
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from sqlalchemy import select, delete
from app import app
from extensions import db
from models import (
    Categoria, Producto, Proveedor, Usuario,
    Compra, DetalleCompra, Venta, DetalleVenta,
    Autoconsumo, MovimientoInventario
)


def probar_reportes():
    password = getpass("Contraseña del administrador: ")
    identificador = uuid4().hex[:8]

    categoria_id = None
    proveedor_id = None
    producto_id = None
    vendedor_id = None

    hoy = datetime.now(
        ZoneInfo("America/Guatemala")
    ).date()

    periodo = f"desde={hoy}&hasta={hoy}"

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

            def post(ruta, datos):
                respuesta = cliente.post(
                    ruta,
                    json=datos,
                    headers=headers
                )

                assert respuesta.status_code == 201, respuesta.get_json()

                return respuesta.json

            def obtener_resumen():
                respuesta = cliente.get(
                    f"/api/reportes/resumen?{periodo}"
                )

                assert respuesta.status_code == 200

                return respuesta.json

            # Guardamos los valores existentes antes de la prueba
            inicial = obtener_resumen()

            categoria = post(
                "/api/categorias",
                {"nombre": f"Categoria {identificador}"}
            )

            categoria_id = categoria["id"]

            proveedor = post(
                "/api/proveedores",
                {"nombre": f"Proveedor {identificador}"}
            )

            proveedor_id = proveedor["id"]

            producto = post(
                "/api/productos",
                {
                    "codigo": f"TEST-{identificador}",
                    "nombre": "Producto temporal",
                    "precio_compra": "5.00",
                    "precio_venta": "8.00",
                    "stock_minimo": 20,
                    "categoria_id": categoria_id
                }
            )

            producto_id = producto["id"]

            post(
                "/api/compras",
                {
                    "proveedor_id": proveedor_id,
                    "detalles": [
                        {
                            "producto_id": producto_id,
                            "cantidad": 50,
                            "costo_unitario": "5.00"
                        }
                    ]
                }
            )

            print("[OK] Compra temporal registrada")

            post(
                "/api/ventas",
                {
                    "metodo_pago": "efectivo",
                    "detalles": [
                        {
                            "producto_id": producto_id,
                            "cantidad": 30
                        }
                    ]
                }
            )

            print("[OK] Venta temporal registrada")

            post(
                "/api/autoconsumos",
                {
                    "producto_id": producto_id,
                    "cantidad": 5,
                    "responsable": "Propietario",
                    "motivo": "Prueba de reportes"
                }
            )

            print("[OK] Autoconsumo temporal registrado")

            actual = obtener_resumen()

            def diferencia(seccion, campo):
                return (
                    Decimal(str(actual[seccion][campo]))
                    - Decimal(str(inicial[seccion][campo]))
                )

            assert diferencia("ventas", "cantidad") == 1
            assert diferencia("ventas", "total") == Decimal("240.00")

            print("[OK] Total de ventas correcto")

            assert diferencia("ventas", "costo") == Decimal("150.00")

            print("[OK] Costo de productos vendidos correcto")

            assert diferencia(
                "ventas", "ganancia_bruta"
            ) == Decimal("90.00")

            print("[OK] Ganancia bruta correcta")

            assert diferencia("compras", "cantidad") == 1
            assert diferencia("compras", "total") == Decimal("250.00")

            print("[OK] Total de compras correcto")

            assert diferencia("autoconsumo", "registros") == 1
            assert diferencia("autoconsumo", "unidades") == 5

            assert diferencia(
                "autoconsumo", "costo_total"
            ) == Decimal("25.00")

            print("[OK] Costo de autoconsumo correcto")

            assert diferencia("inventario", "existencias") == 15

            print("[OK] Existencias correctas")

            assert diferencia(
                "inventario", "valor_costo"
            ) == Decimal("75.00")

            assert diferencia(
                "inventario", "valor_venta_estimado"
            ) == Decimal("120.00")

            print("[OK] Valor del inventario correcto")

            assert diferencia("inventario", "stock_bajo") == 1

            print("[OK] Indicador de stock bajo correcto")

            respuesta = cliente.get("/api/reportes/stock-bajo")

            assert respuesta.status_code == 200

            alerta = next(
                (
                    p for p in respuesta.json
                    if p["id"] == producto_id
                ),
                None
            )

            assert alerta is not None
            assert alerta["stock"] == 15
            assert alerta["stock_minimo"] == 20
            assert alerta["faltante"] == 5

            print("[OK] Producto incluido en alertas de stock")

            respuesta = cliente.get(
                f"/api/reportes/ventas-diarias?{periodo}"
            )

            assert respuesta.status_code == 200
            assert len(respuesta.json) == 1

            assert Decimal(
                respuesta.json[0]["total"]
            ) == Decimal(actual["ventas"]["total"])

            print("[OK] Reporte de ventas diarias correcto")

            respuesta = cliente.get(
                "/api/reportes/productos-mas-vendidos"
                f"?{periodo}&limite=100"
            )

            assert respuesta.status_code == 200

            ranking = next(
                (
                    p for p in respuesta.json
                    if p["producto_id"] == producto_id
                ),
                None
            )

            assert ranking is not None
            assert ranking["unidades_vendidas"] == 30
            assert ranking["ingresos"] == "240.00"

            print("[OK] Ranking de productos correcto")

            # Verificamos que las ventas anuladas no alteren los reportes
            venta = post(
                "/api/ventas",
                {
                    "metodo_pago": "efectivo",
                    "detalles": [
                        {
                            "producto_id": producto_id,
                            "cantidad": 2
                        }
                    ]
                }
            )

            respuesta = cliente.patch(
                f"/api/ventas/{venta['id']}/anular",
                headers=headers
            )

            assert respuesta.status_code == 200

            posterior = obtener_resumen()

            assert posterior["ventas"] == actual["ventas"]
            assert posterior["inventario"] == actual["inventario"]

            print("[OK] Ventas anuladas excluidas del reporte")

            compra = post(
                "/api/compras",
                {
                    "proveedor_id": proveedor_id,
                    "detalles": [
                        {
                            "producto_id": producto_id,
                            "cantidad": 10,
                            "costo_unitario": "5.00"
                        }
                    ]
                }
            )

            respuesta = cliente.patch(
                f"/api/compras/{compra['id']}/anular",
                headers=headers
            )

            assert respuesta.status_code == 200

            posterior = obtener_resumen()

            assert posterior["compras"] == actual["compras"]
            assert posterior["inventario"] == actual["inventario"]

            print("[OK] Compras anuladas excluidas del reporte")

            manana = hoy + timedelta(days=1)

            respuesta = cliente.get(
                "/api/reportes/ventas-diarias"
                f"?desde={manana}&hasta={manana}"
            )

            assert respuesta.status_code == 200
            assert respuesta.json[0]["cantidad"] == 0
            assert respuesta.json[0]["total"] == "0.00"

            print("[OK] Dias sin ventas incluidos correctamente")

            respuesta = cliente.get(
                "/api/reportes/resumen?desde=fecha-invalida"
            )

            assert respuesta.status_code == 400

            print("[OK] Fechas invalidas rechazadas")

            respuesta = cliente.get(
                "/api/reportes/resumen"
                f"?desde={manana}&hasta={hoy}"
            )

            assert respuesta.status_code == 400

            print("[OK] Rango de fechas invertido rechazado")

            respuesta = cliente.get(
                "/api/reportes/productos-mas-vendidos?limite=0"
            )

            assert respuesta.status_code == 400

            print("[OK] Limite invalido rechazado")

        # Comprobamos la proteccion de los reportes financieros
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

            print("[OK] Vendedor autenticado")

            for ruta in (
                "resumen",
                "ventas-diarias",
                "productos-mas-vendidos",
                "stock-bajo"
            ):
                respuesta = cliente.get(f"/api/reportes/{ruta}")
                assert respuesta.status_code == 403

            print("[OK] Reportes restringidos al administrador")

    finally:

        # Eliminamos solamente los registros temporales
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
    probar_reportes()
