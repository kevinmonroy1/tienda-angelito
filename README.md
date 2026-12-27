# Tienda Angelito

Sistema web de gestión comercial diseñado para facilitar la
administración y operación diaria de pequeños comercios.

Desarrollado con Python, Flask y PostgreSQL, cuenta con una
interfaz moderna, adaptable y con soporte para modo claro y oscuro.

## Funcionalidades

- Apertura y cierre de jornadas comerciales.
- Control y cuadre de caja.
- Punto de venta y comprobantes imprimibles.
- Gestión de productos y categorías.
- Control de inventario y Kardex.
- Gestión de proveedores y compras.
- Costo promedio ponderado de inventario.
- Control de fiados y abonos.
- Registro de gastos y autoconsumos.
- Estadísticas y reportes financieros.
- Exportación de datos a Excel y JSON.
- Administración de usuarios y roles.
- Historial de auditoría.

## Tecnologías

| Tecnología | Propósito |
|---|---|
| Python | Lógica del sistema |
| Flask | Framework backend |
| PostgreSQL | Base de datos relacional |
| SQLAlchemy | Gestión de modelos y consultas |
| Alembic | Migraciones de base de datos |
| HTML5 | Estructura de interfaces |
| CSS3 | Diseño visual |
| JavaScript | Interactividad |
| Git | Control de versiones |

## Arquitectura

El proyecto utiliza una arquitectura modular para facilitar
su mantenimiento, organización y escalabilidad.

```text
tienda-angelito/
├── models/
├── routes/
├── services/
├── migrations/
├── static/
│   ├── css/
│   └── js/
├── templates/
├── tests/
├── app.py
├── config.py
├── commands.py
├── permissions.py
├── requirements.txt
└── .env.example
```

## Instalación local

### Requisitos

- Python 3.13
- PostgreSQL
- Git

### Clonar el repositorio

```bash
git clone https://github.com/kevinmonroy1/tienda-angelito.git
cd tienda-angelito
```

### Configurar el entorno

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Crear una base de datos PostgreSQL y completar las variables
de entorno con las credenciales correspondientes y una clave
secreta segura.

### Aplicar las migraciones

```bash
python -m flask --app app db upgrade
```

### Crear el administrador

```bash
python -m flask --app app crear-admin
```

### Ejecutar el sistema

```bash
python -m flask --app app run
```

Acceder desde el navegador a:

http://127.0.0.1:5000/login

## Seguridad

- Autenticación mediante sesiones.
- Contraseñas protegidas mediante hash.
- Protección CSRF.
- Control de acceso basado en roles.
- Limitación de intentos de inicio de sesión.
- Credenciales mediante variables de entorno.
- Validaciones del lado del servidor.
- Transacciones de base de datos.
- Registro de auditoría.

## Privacidad

Este repositorio contiene únicamente el código fuente del sistema.

Las credenciales, bases de datos comerciales y registros privados
no forman parte del repositorio.

## Estado del proyecto

Sistema funcional, desarrollado y probado en un entorno local.
No cuenta con una instancia comercial de acceso público.

## Autor

**Kevin Monroy**

- GitHub: [kevinmonroy1](https://github.com/kevinmonroy1)

---

Designed & Developed by Kevin Monroy 👾
