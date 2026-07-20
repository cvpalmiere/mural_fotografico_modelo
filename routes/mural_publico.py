import os

from flask import Blueprint, current_app, jsonify, redirect, render_template, request, session, send_file, url_for

from models import db
from models.mural import Mural
from services.log_service import log_senha_casal_falha, log_senha_casal_sucesso, log_download_zip
from services.zip_service import get_caminho_zip, iniciar_geracao_zip_background

mural_bp = Blueprint("mural", __name__, url_prefix="/m")


@mural_bp.route("/<token>")
def capa(token):
    mural = Mural.query.filter_by(token=token).first_or_404()
    if mural.is_rascunho():
        return render_template("mural/capa.html", mural=None, erro="Em breve")
    return redirect(url_for("mural.tela_senha", token=token))


@mural_bp.route("/<token>/senha", methods=["GET"])
def tela_senha(token):
    mural = Mural.query.filter_by(token=token).first_or_404()
    if mural.is_rascunho():
        return redirect(url_for("mural.capa", token=token))
    if session.get(f"mural_{token}"):
        return redirect(url_for("mural.galeria", token=token))
    return render_template("mural/senha.html", mural=mural)


@mural_bp.route("/<token>/senha", methods=["POST"])
def verificar_senha(token):
    mural = Mural.query.filter_by(token=token).first_or_404()

    if mural.esta_bloqueado:
        minutos = mural.minutos_restantes_bloqueio()
        return render_template(
            "mural/senha.html", mural=mural,
            erro=f"Muitas tentativas. Tente novamente em {minutos} min.",
        )

    senha = request.form.get("senha", "")

    if mural.verificar_senha(senha):
        mural.resetar_tentativas()
        session[f"mural_{token}"] = True
        log_senha_casal_sucesso(mural.nome_noivos)
        return redirect(url_for("mural.galeria", token=token))

    max_tentativas = current_app.config["MAX_TENTATIVAS"]
    minutos_bloqueio = current_app.config["BLOQUEIO_MINUTOS"]
    mural.registrar_tentativa_falha(max_tentativas, minutos_bloqueio)
    log_senha_casal_falha(mural.nome_noivos, request.remote_addr)

    if mural.esta_bloqueado:
        erro = f"Muitas tentativas. Bloqueado por {minutos_bloqueio} minutos."
    else:
        erro = "Senha incorreta."

    return render_template("mural/senha.html", mural=mural, erro=erro)


@mural_bp.route("/<token>/galeria")
def galeria(token):
    mural = Mural.query.filter_by(token=token).first_or_404()

    if not session.get(f"mural_{token}"):
        return redirect(url_for("mural.tela_senha", token=token))

    fotos_mural = [f for f in mural.fotos if f.tipo == "mural"]
    return render_template("mural/galeria.html", mural=mural, fotos=fotos_mural)


@mural_bp.route("/<token>/zip-status")
def zip_status(token):
    """Consultado via JS (poll) pela tela da galeria, pra saber se o
    ZIP já está pronto sem precisar recarregar a página."""
    mural = Mural.query.filter_by(token=token).first_or_404()
    if not session.get(f"mural_{token}"):
        return jsonify({"ok": False}), 403
    return jsonify({
        "status": mural.zip_status,
        "erro": mural.zip_erro_mensagem,
    })


@mural_bp.route("/<token>/download")
def download(token):
    """Antes: gerava o ZIP na hora, dentro dessa mesma requisição -
    pra eventos de milhares de fotos isso significa minutos com a
    conexão aberta e o site travado pra todo mundo. Agora: dispara a
    geração em background (se ainda não tiver rodado) e mostra uma tela
    de "preparando", que fica consultando /zip-status sozinha."""
    mural = Mural.query.filter_by(token=token).first_or_404()

    if not session.get(f"mural_{token}"):
        return redirect(url_for("mural.tela_senha", token=token))

    caminho_zip = get_caminho_zip(mural)

    if mural.zip_status == "pronto" and os.path.exists(caminho_zip):
        log_download_zip(mural.nome_noivos)
        return send_file(caminho_zip, as_attachment=True, download_name=f"{mural.nome_noivos}.zip")

    if mural.zip_status not in ("gerando",):
        iniciar_geracao_zip_background(mural)

    return render_template("mural/preparando_zip.html", mural=mural)


@mural_bp.route("/<token>/download/arquivo")
def download_arquivo(token):
    """Rota final que só serve o arquivo quando o status confirma
    'pronto' - chamada pela tela de preparando_zip.html depois do poll."""
    mural = Mural.query.filter_by(token=token).first_or_404()
    if not session.get(f"mural_{token}"):
        return redirect(url_for("mural.tela_senha", token=token))

    caminho_zip = get_caminho_zip(mural)
    if mural.zip_status != "pronto" or not os.path.exists(caminho_zip):
        return redirect(url_for("mural.download", token=token))

    log_download_zip(mural.nome_noivos)
    return send_file(caminho_zip, as_attachment=True, download_name=f"{mural.nome_noivos}.zip")
