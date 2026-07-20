from cryptography.fernet import Fernet
from flask import current_app


def _fernet():
    chave = current_app.config["FERNET_KEY"]
    if isinstance(chave, str):
        chave = chave.encode("utf-8")
    return Fernet(chave)


def encriptar_senha_casal(senha_texto_puro):
    return _fernet().encrypt(senha_texto_puro.encode("utf-8"))


def decriptar_senha_casal(senha_cifrada):
    return _fernet().decrypt(senha_cifrada).decode("utf-8")