"""Configuración del servidor central.

Todo valor que cambia entre ambientes se lee de variables de entorno, con
valores por omisión que coinciden con deploy/compose.yaml para desarrollo.
"""

import os
from pathlib import Path
from typing import Any

import django_stubs_ext
from django.core.exceptions import ImproperlyConfigured

# Permite escribir ModelAdmin[Modelo] y similares, que exige mypy estricto.
django_stubs_ext.monkeypatch()

BASE_DIR = Path(__file__).resolve().parent.parent


def _env(nombre: str, por_omision: str) -> str:
    return os.environ.get(nombre, por_omision)


def _env_bool(nombre: str, por_omision: bool) -> bool:
    return _env(nombre, str(por_omision)).lower() in {"1", "true", "si", "sí", "yes"}


DEBUG = _env_bool("TURNOS_DEBUG", True)
SECRET_KEY = _env("TURNOS_SECRET_KEY", "solo-para-desarrollo-no-usar-en-produccion")
if not DEBUG and ("TURNOS_SECRET_KEY" not in os.environ or len(SECRET_KEY) < 50):
    # Firma sesiones y CSRF: en producción no puede ser la de desarrollo ni una débil.
    raise ImproperlyConfigured(
        "Defina TURNOS_SECRET_KEY con al menos 50 caracteres aleatorios "
        "(deploy/turnos.env.ejemplo explica cómo generarla)."
    )
ALLOWED_HOSTS = _env("TURNOS_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
CSRF_TRUSTED_ORIGINS = _env("TURNOS_CSRF_TRUSTED_ORIGINS", "https://localhost:8443").split(",")
if DEBUG:
    # Servidores de Vite de las SPA (README); redirigen /api con el Origin del navegador.
    CSRF_TRUSTED_ORIGINS += [f"http://localhost:{puerto}" for puerto in (5173, 5174, 5175)]

# Detrás del proxy inverso HTTPS (deploy/Caddyfile), que informa el esquema original.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG

INSTALLED_APPS = [
    "config.apps.AdminTurnos",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "drf_spectacular_sidecar",
    "configuracion",
    "accesos",
    "dispositivos",
    "pacientes",
    "flujos",
    "turnos",
    "atencion",
    "sala",
    "auditoria",
    "respaldo",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# Avisos en vivo a las pantallas. El estado vive en PostgreSQL; Redis solo reparte avisos.
CHANNEL_LAYERS: dict[str, dict[str, Any]] = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [
                {
                    "address": _env("TURNOS_REDIS_URL", "redis://127.0.0.1:6379/0"),
                    # channels_redis espera mensajes bloqueando 5 s (brpop_timeout) y
                    # redis-py 8 corta la lectura a los 5 s por omisión: el consumidor
                    # caía y las pantallas se desconectaban cada 5 s.
                    "socket_timeout": 15,
                }
            ]
        },
    }
}

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": _env("POSTGRES_DB", "turnos"),
        "USER": _env("POSTGRES_USER", "turnos"),
        "PASSWORD": _env("POSTGRES_PASSWORD", "turnos-dev"),
        "HOST": _env("POSTGRES_HOST", "127.0.0.1"),
        "PORT": _env("POSTGRES_PORT", "5432"),
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "es-cl"
TIME_ZONE = "America/Santiago"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    # El encabezado de equipo va primero: si un navegador con sesión de usuario abre
    # también una pantalla, cada solicitud del equipo se identifica como el equipo.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "dispositivos.autenticacion.AutenticacionDispositivo",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "API de gestión de turnos",
    "VERSION": "0.1.0",
    # Swagger UI servido por el propio servidor: funciona sin Internet (PR-22).
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "REDOC_DIST": "SIDECAR",
}

# Registro: advertencias y errores (con su traza) a stderr también sin DEBUG,
# para que journalctl -u turnos.service los muestre (docs/mantenimiento.md).
LOGGING: dict[str, Any] = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "{levelname} {name}: {message}", "style": "{"}},
    "handlers": {"stderr": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["stderr"], "level": "WARNING"},
}
