import os
import shutil
import uuid

from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError


class ArquivoInvalido(ValueError):
    """Erro de validação de upload - vira mensagem de erro pro usuário."""


def _extensao(filename):
    if not filename or "." not in filename:
        return ""
    return filename.rsplit(".", 1)[1].lower()


def _tamanho_bytes(arquivo):
    arquivo.stream.seek(0, 2)
    tamanho = arquivo.stream.tell()
    arquivo.stream.seek(0)
    return tamanho


def validar_arquivo(arquivo):
    config = current_app.config

    ext = _extensao(arquivo.filename)
    if ext not in config["ALLOWED_EXTENSIONS"]:
        raise ArquivoInvalido(f"Formato .{ext or '?'} não permitido. Use JPEG, PNG ou WebP.")

    if arquivo.mimetype not in config["ALLOWED_MIME_TYPES"]:
        raise ArquivoInvalido("Tipo de arquivo não permitido.")

    tamanho = _tamanho_bytes(arquivo)
    if tamanho == 0:
        raise ArquivoInvalido("Arquivo vazio.")
    if tamanho > config["MAX_FOTO_BYTES"]:
        raise ArquivoInvalido(
            f"Arquivo muito grande ({tamanho / 1024 / 1024:.1f}MB). "
            f"Limite: {config['MAX_FOTO_MB']}MB por foto."
        )

    try:
        with Image.open(arquivo.stream) as img:
            img.verify()
    except (UnidentifiedImageError, OSError) as exc:
        raise ArquivoInvalido("O arquivo não é uma imagem válida.") from exc
    finally:
        arquivo.stream.seek(0)


def validar_arquivo_leve(arquivo):
    """Validação rápida pra upload em massa (milhares de fotos): checa
    extensão, Content-Type, tamanho e usa Image.verify() (só lê o
    cabeçalho, não decodifica o pixel todo - muito mais rápido que abrir
    + redimensionar + resalvar). Não faz limpeza de EXIF nem gera
    thumbnail - essas fotos vão direto pro ZIP do evento completo, não
    são exibidas na tela, então não precisam desse processamento.

    Isso significa que a foto final no ZIP mantém o EXIF original
    (inclusive GPS, se a câmera gravar) - decisão consciente pra não
    pagar o custo de reprocessar milhares de fotos.
    """
    validar_arquivo(arquivo)


def salvar_foto_bruta(arquivo, mural):
    validar_arquivo_leve(arquivo)
    config = current_app.config

    ext = _extensao(arquivo.filename)
    nome_unico = f"{uuid.uuid4()}.{ext}"

    pasta_evento = os.path.join(config["UPLOAD_FOLDER"], mural.token, "evento_completo")
    os.makedirs(pasta_evento, exist_ok=True)

    total, used, free = shutil.disk_usage(pasta_evento)
    if free < 500 * 1024 * 1024:
        raise ArquivoInvalido("Espaço em disco insuficiente. Contate o suporte.")

    caminho = os.path.join(pasta_evento, nome_unico)
    arquivo.stream.seek(0)

    try:
        arquivo.save(caminho)
    except OSError as exc:
        from services.log_service import log_erro_disco
        log_erro_disco(mural.nome_noivos, exc)
        raise ArquivoInvalido("Erro ao salvar arquivo. Disco cheio?")

    return {"arquivo": os.path.join(mural.token, "evento_completo", nome_unico)}


def salvar_foto(arquivo, mural):
    validar_arquivo(arquivo)
    config = current_app.config

    ext = _extensao(arquivo.filename)
    nome_unico = f"{uuid.uuid4()}.{ext}"

    pasta_mural = os.path.join(config["UPLOAD_FOLDER"], mural.token)
    pasta_original = os.path.join(pasta_mural, "originais")
    pasta_thumb = os.path.join(pasta_mural, "thumb")
    os.makedirs(pasta_original, exist_ok=True)
    os.makedirs(pasta_thumb, exist_ok=True)

    total, used, free = shutil.disk_usage(pasta_mural)
    if free < 500 * 1024 * 1024:
        raise ArquivoInvalido("Espaço em disco insuficiente.")

    caminho_original = os.path.join(pasta_original, nome_unico)
    caminho_thumb = os.path.join(pasta_thumb, nome_unico)

    with Image.open(arquivo.stream) as img:
        img = ImageOps.exif_transpose(img)
        largura, altura = img.size
        img.convert("RGB").save(caminho_original, quality=92)

        thumb = img.copy()
        thumb_max = config["THUMB_MAX_DIMENSAO"]
        thumb.thumbnail((thumb_max, thumb_max))
        thumb.convert("RGB").save(caminho_thumb, quality=85)

    return {
        "arquivo_thumb": "/".join([mural.token, "thumb", nome_unico]),
        "arquivo_original": "/".join([mural.token, "originais", nome_unico]),
        "largura": largura,
        "altura": altura,
    }