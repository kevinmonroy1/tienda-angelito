import click
from sqlalchemy import select
from extensions import db
from models.usuario import Usuario


def registrar_comandos(app):

    @app.cli.command("crear-admin")
    @click.option("--nombre", prompt="Nombre completo")
    @click.option("--username", prompt="Usuario")
    @click.password_option()
    def crear_admin(nombre, username, password):
        username = username.strip().lower()
        nombre = nombre.strip()

        if not nombre or not username:
            raise click.ClickException("Complete todos los campos")

        if len(nombre) > 100 or len(username) > 50:
            raise click.ClickException("Nombre o usuario demasiado largo")

        if len(password) < 12:
            raise click.ClickException(
                "La contraseña debe tener al menos 12 caracteres"
            )

        existe = db.session.scalar(
            select(Usuario).where(Usuario.username == username)
        )

        if existe:
            raise click.ClickException("El usuario ya existe")

        administrador = Usuario(
            nombre=nombre,
            username=username,
            rol="administrador",
            activo=True
        )

        administrador.establecer_password(password)

        # Guardamos el administrador con su contraseña hasheada
        db.session.add(administrador)
        db.session.commit()

        click.echo("Administrador creado correctamente")
