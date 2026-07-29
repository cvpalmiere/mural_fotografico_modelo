import json
import logging
import uuid
from datetime import datetime, timezone
from flask import has_request_context, request

logger = logging.getLogger("mural_fotografico")
logger.setLevel(logging.INFO)

if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)


class LogSanitizer:
    CAMPOS_SENSIVEIS = {"senha", "password", "token", "secret", "csrf_token", "senha_hash", "senha_casal_cifrada"}

    @staticmethod
    def sanitize(dados):
        if isinstance(dados, dict):
            return {k: "[REDACTED]" if k.lower() in LogSanitizer.CAMPOS_SENSIVEIS else LogSanitizer.sanitize(v)
                    for k, v in dados.items()}
        if isinstance(dados, list):
            return [LogSanitizer.sanitize(v) for v in dados]
        if isinstance(dados, str) and any(s in dados.lower() for s in LogSanitizer.CAMPOS_SENSIVEIS):
            return "[REDACTED]"
        return dados


def _request_context():
    if not has_request_context():
        return {}
    request_id = getattr(request, "request_id", None)
    if not request_id:
        request.request_id = str(uuid.uuid4())
        request_id = request.request_id
    return {
        "request_id": request_id,
        "ip": request.remote_addr,
        "method": request.method,
        "path": request.path,
    }


def _log(level, acao, contexto_extra=None, **kwargs):
    entrada = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "acao": acao,
        **_request_context(),
    }
    if contexto_extra:
        entrada.update(LogSanitizer.sanitize(contexto_extra))
    entrada.update(LogSanitizer.sanitize(kwargs))
    getattr(logger, level.lower())(json.dumps(entrada, ensure_ascii=False))


def info(acao, **kwargs):
    _log("INFO", acao, **kwargs)


def warning(acao, **kwargs):
    _log("WARNING", acao, **kwargs)


def error(acao, **kwargs):
    _log("ERROR", acao, **kwargs)


def fatal(acao, **kwargs):
    _log("FATAL", acao, **kwargs)


# ---------- Acoes especificas (compatibilidade) ----------

def log_login_falha(ip):
    info("LOGIN_FALHA", ip=ip)


def log_login_sucesso():
    info("LOGIN_SUCESSO")


def log_mural_criado(nome):
    info("MURAL_CRIADO", mural=nome)


def log_mural_excluido(nome):
    info("MURAL_EXCLUIDO", mural=nome)


def log_mural_publicado(nome):
    info("MURAL_PUBLICADO", mural=nome)


def log_foto_upload(mural_nome, qtd):
    info("FOTO_UPLOAD", mural=mural_nome, quantidade=qtd)


def log_download_zip(mural_nome):
    info("DOWNLOAD_ZIP", mural=mural_nome)


def log_senha_casal_falha(mural_nome, ip):
    info("SENHA_CASAL_FALHA", mural=mural_nome, ip=ip)


def log_senha_casal_sucesso(mural_nome):
    info("SENHA_CASAL_SUCESSO", mural=mural_nome)


def log_erro_zip(mural_nome, erro_msg):
    error("ZIP_ERRO", mural=mural_nome, erro=str(erro_msg)[:500])


def log_erro_disco(mural_nome, erro_msg):
    error("DISCO_ERRO", mural=mural_nome, erro=str(erro_msg)[:500])


def log_evento(tipo, mensagem):
    info(tipo, mensagem=mensagem)
