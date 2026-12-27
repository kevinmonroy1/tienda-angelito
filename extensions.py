from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# Extensiones utilizadas por el sistema
db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
csrf = CSRFProtect()

# Limitamos las solicitudes repetidas desde una misma direccion
limiter = Limiter(
    key_func=get_remote_address,
    storage_uri="memory://"
)
