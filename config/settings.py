"""Configuración del Sistema Agropecuario Vallegrande.

Los valores sensibles se leen de variables de entorno (ver .env.example).
La base de datos es siempre PostgreSQL (DATABASE_URL), en desarrollo y en producción.
"""
import os
import sys
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def _cargar_env(ruta):
    """Carga un archivo .env simple (CLAVE=valor) sin dependencias extra."""
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


def _carpeta_principal(base):
    """Carpeta principal del repositorio cuando el código corre desde un git worktree.

    En un worktree, `.git` es un archivo con "gitdir: <repo>/.git/worktrees/<nombre>".
    Las fotos subidas y el .env deben vivir en un solo lugar (la carpeta principal),
    porque la base de datos es compartida: si cada worktree guardara sus propias
    fotos, al arrancar desde otra carpeta las imágenes se verían rotas.
    """
    git = base / ".git"
    if not git.is_file():
        return base
    try:
        texto = git.read_text(encoding="utf-8").strip()
    except OSError:
        return base
    if not texto.startswith("gitdir:"):
        return base
    gitdir = Path(texto.split(":", 1)[1].strip())
    if not gitdir.is_absolute():
        gitdir = (base / gitdir).resolve()
    # <repo>/.git/worktrees/<nombre> → <repo>
    if gitdir.parent.name == "worktrees" and gitdir.parent.parent.name == ".git":
        return gitdir.parent.parent.parent
    return base


CARPETA_DATOS = _carpeta_principal(BASE_DIR)

_cargar_env(BASE_DIR / ".env")
if CARPETA_DATOS != BASE_DIR:
    _cargar_env(CARPETA_DATOS / ".env")

DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "solo-para-desarrollo-cambiar-en-produccion" if DEBUG else "",
)
if not SECRET_KEY:
    raise RuntimeError("Defina DJANGO_SECRET_KEY en producción.")

ALLOWED_HOSTS = [
    h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()
]
if DEBUG:
    # Desarrollo: acepta cualquier subdominio de localhost (admin.localhost, productor.localhost, ...).
    # Cada nombre guarda su propia sesión, así se pueden tener varias cuentas abiertas a la vez
    # en ventanas de Chrome distintas, por ejemplo http://admin.localhost:8000 y http://productor.localhost:8000
    ALLOWED_HOSTS.append(".localhost")
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]
CSRF_FAILURE_VIEW = "apps.cuentas.errores.fallo_csrf"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "apps.cuentas",
    "apps.catalogo",
    "apps.enfermedades",
    "apps.ciclos",
    "apps.consultas",
    "apps.alertas",
    "apps.reportes",
    "apps.sitio",
    "apps.mercado",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "apps.cuentas.middleware.PaginaErrorSimpleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "apps.cuentas.middleware.RedireccionSinConexionMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.cuentas.context_processors.menu",
                # EDITABLE: los textos de portada, Misión, Visión y contacto están en config/contenido_sitio.py
                "apps.sitio.context_processors.contenido",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

if not os.environ.get("DATABASE_URL"):
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured(
        "Falta DATABASE_URL. Agregue al archivo .env la conexión a PostgreSQL, por ejemplo: "
        "DATABASE_URL=postgres://agrovalle:CONTRASEÑA@localhost:5432/agrovalle"
    )

DATABASES = {"default": dj_database_url.config(conn_max_age=600)}

AUTH_USER_MODEL = "cuentas.Usuario"
# Reglas de contraseña recomendadas por Django; los formularios de cuentas las aplican
# con ContrasenaSeguraMixin (apps/cuentas/forms.py).
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "cuentas:login"
LOGIN_REDIRECT_URL = "cuentas:inicio"
LOGOUT_REDIRECT_URL = "publico:inicio"

LANGUAGE_CODE = "es-bo"
TIME_ZONE = "America/La_Paz"
USE_I18N = True
USE_TZ = True
# Traducciones propias (textos nuevos de Django que aún no vienen en español)
LOCALE_PATHS = [BASE_DIR / "locale"]

# Clima en vivo de la portada (Open-Meteo). Se apaga en los tests para no usar la red.
CLIMA_ACTIVO = os.environ.get("CLIMA_ACTIVO", "1") == "1" and "test" not in sys.argv[1:2]

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
        if not DEBUG else "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

MEDIA_URL = "media/"
MEDIA_ROOT = Path(os.environ.get("DJANGO_MEDIA_ROOT", CARPETA_DATOS / "media"))
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # Activar cuando el certificado HTTPS ya funcione en el dominio.
    if os.environ.get("DJANGO_HTTPS") == "1":
        SECURE_SSL_REDIRECT = True
        SECURE_HSTS_SECONDS = 60 * 60 * 24 * 365
        SECURE_HSTS_INCLUDE_SUBDOMAINS = True
        SECURE_HSTS_PRELOAD = True

from django.contrib.messages import constants as _msg  # noqa: E402

MESSAGE_TAGS = {_msg.SUCCESS: "exito", _msg.WARNING: "alerta", _msg.ERROR: "error", _msg.INFO: "info"}

# Notificaciones push (generar con: python manage.py generar_vapid)
VAPID_PUBLIC_KEY = os.environ.get("VAPID_PUBLIC_KEY", "")
VAPID_PRIVATE_KEY = os.environ.get("VAPID_PRIVATE_KEY", "")
VAPID_EMAIL = os.environ.get("VAPID_EMAIL", "soporte@agrovalle.local")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"consola": {"class": "logging.StreamHandler"}},
    "loggers": {"apps": {"handlers": ["consola"], "level": "INFO"}},
}

# Sesiones largas: los productores no deberían tener que iniciar sesión cada día.
SESSION_COOKIE_AGE = 60 * 60 * 24 * 90
