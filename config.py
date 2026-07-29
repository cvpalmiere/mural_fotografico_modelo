import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")
    if not SECRET_KEY:
        raise RuntimeError(
            "SECRET_KEY não definida no .env. Gere uma com:\n"
            "  python -c \"import secrets; print(secrets.token_hex(32))\""
        )

    SENHA_ADMIN = os.getenv("SENHA_ADMIN")
    if not SENHA_ADMIN:
        raise RuntimeError("SENHA_ADMIN não definida no .env.")

    SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(BASE_DIR, "mural.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
    ZIP_FOLDER = os.path.join(BASE_DIR, "zips")

    MAX_FOTO_MB = int(os.getenv("MAX_FOTO_MB", 20))
    MAX_FOTO_BYTES = MAX_FOTO_MB * 1024 * 1024
    MAX_CONTENT_LENGTH = MAX_FOTO_BYTES * 25

    ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
    ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
    THUMB_MAX_DIMENSAO = 800

    MAX_TENTATIVAS = int(os.getenv("MAX_TENTATIVAS", 5))
    BLOQUEIO_MINUTOS = int(os.getenv("BLOQUEIO_MINUTOS", 15))

    GRID_TAMANHO_OPCOES = [8, 9, 10, 12, 15, 16, 18, 20]

    FLASK_ENV = os.getenv("FLASK_ENV", "development")
    DEBUG = FLASK_ENV != "production"

    # Seguranca de cookies e sessao
    SESSION_COOKIE_SECURE = os.getenv("FLASK_ENV") != "development"
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_HTTPONLY = True
    PERMANENT_SESSION_LIFETIME = 28800

