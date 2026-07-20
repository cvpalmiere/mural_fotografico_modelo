import os
import shutil
from datetime import datetime

from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models import db
from models.foto import Foto
from models.mural import Mural
from services.foto_service import ArquivoInvalido, salvar_foto, salvar_foto_bruta
from services.link_service import gerar_token
from services.zip_service import invalidar_zip

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _grid_valido(valor, padrao=18):
    try:
        valor = int(valor)
    except (TypeError, ValueError):
        return padrao
    opcoes = current_app.config["GRID_TAMANHO_OPCOES"]
    return valor if valor in opcoes else padrao


@admin_bp.route("/")
@login_required
def dashboard():
    murais = Mural.query.filter_by(fotografa_id=current_user.id).order_by(Mural.criado_em.desc()).all()
    return render_template("admin/dashboard.html", murais=murais)


@admin_bp.route("/mural/novo", methods=["GET", "POST"])
@login_required
def criar_mural():
    if request.method == "POST":
        nome = request.form.get("nome_noivos")
        tipo = request.form.get("tipo", "casamento")
        senha = request.form.get("senha_casal")
        data_evento_str = request.form.get("data_evento")
        mensagem = request.form.get("mensagem")

        grid_tamanho = _grid_valido(request.form.get("grid_tamanho"), padrao=18)

        if not nome or not senha:
            flash("Nome e senha são obrigatórios.")
            return render_template("admin/criar_mural.html")

        data_evento = None
        if data_evento_str:
            try:
                data_evento = datetime.strptime(data_evento_str, "%Y-%m-%d").date()
            except ValueError:
                pass

        token = gerar_token()
        mural = Mural(
            token=token,
            nome_noivos=nome,
            tipo=tipo,
            grid_tamanho=grid_tamanho,
            fotografa_id=current_user.id,
            data_evento=data_evento,
            mensagem=mensagem if mensagem else None,
        )
        mural.set_senha_casal(senha)
        db.session.add(mural)
        db.session.commit()

        from services.log_service import log_mural_criado
        log_mural_criado(nome)

        return redirect(url_for("admin.editar_mural", token=token))

    return render_template("admin/criar_mural.html")


@admin_bp.route("/mural/<token>/editar", methods=["GET", "PUT"])
@login_required
def editar_mural(token):
    mural = Mural.query.filter_by(token=token, fotografa_id=current_user.id).first_or_404()

    if request.method == "PUT":
        data = request.get_json()
        if data.get("nome_noivos"):
            mural.nome_noivos = data["nome_noivos"]
        if data.get("tipo"):
            mural.tipo = data["tipo"]
        if data.get("data_evento"):
            try:
                mural.data_evento = datetime.strptime(data["data_evento"], "%Y-%m-%d").date()
            except ValueError:
                pass
        if data.get("mensagem") is not None:
            mural.mensagem = data["mensagem"]
        if data.get("status"):
            mural.status = data["status"]
        if data.get("grid_tamanho"):
            mural.grid_tamanho = _grid_valido(data["grid_tamanho"], padrao=mural.grid_tamanho)
        if data.get("foto_capa") is not None:
            mural.foto_capa = data["foto_capa"]
        if data.get("nova_senha_casal"):
            mural.set_senha_casal(data["nova_senha_casal"])

        db.session.commit()
        return jsonify({"ok": True})

    return render_template("admin/configuracoes.html", mural=mural)


@admin_bp.route("/mural/<token>/excluir", methods=["DELETE"])
@login_required
def excluir_mural(token):
    data = request.get_json()
    senha = data.get("senha", "")

    if not current_user.verificar_senha(senha):
        return jsonify({"ok": False, "erro": "Senha incorreta"}), 403

    mural = Mural.query.filter_by(token=token, fotografa_id=current_user.id).first_or_404()

    pasta_mural = os.path.join(current_app.config["UPLOAD_FOLDER"], mural.token)
    if os.path.exists(pasta_mural):
        shutil.rmtree(pasta_mural)

    zip_mural = os.path.join(current_app.config["ZIP_FOLDER"], f"{mural.token}.zip")
    if os.path.exists(zip_mural):
        os.remove(zip_mural)

    from services.log_service import log_mural_excluido
    log_mural_excluido(mural.nome_noivos)

    db.session.delete(mural)
    db.session.commit()

    return jsonify({"ok": True})


@admin_bp.route("/mural/<token>/fotos/upload", methods=["POST"])
@login_required
def upload_fotos(token):
    """Upload curado (fotos do grid): gera thumbnail, remove EXIF,
    aparece no editor pra Mari escolher/posicionar. Pensado pra dezenas
    de fotos, não milhares - pra isso existe /fotos/upload-evento."""
    mural = Mural.query.filter_by(token=token, fotografa_id=current_user.id).first_or_404()

    if "fotos" not in request.files:
        return jsonify({"ok": False, "erro": "Nenhuma foto enviada"}), 400

    arquivos = request.files.getlist("fotos")
    fotos_salvas = []

    for arquivo in arquivos:
        try:
            dados = salvar_foto(arquivo, mural)
        except ArquivoInvalido as e:
            db.session.commit()  # mantém o que já foi processado neste lote
            return jsonify({"ok": False, "erro": str(e)}), 400

        foto = Foto(
            mural_id=mural.id,
            arquivo_thumb=dados["arquivo_thumb"],
            arquivo_original=dados["arquivo_original"],
            largura=dados["largura"],
            altura=dados["altura"],
            tipo="todas",
        )
        db.session.add(foto)
        fotos_salvas.append({"id": None, "thumb": dados["arquivo_thumb"], "original": dados["arquivo_original"]})

    # Antes: um db.session.commit() POR FOTO (lento - cada commit do
    # SQLite é um fsync em disco). Agora: um commit só no fim do lote.
    db.session.commit()
    for item, foto in zip(fotos_salvas, Foto.query.filter_by(mural_id=mural.id).order_by(Foto.id.desc()).limit(len(fotos_salvas)).all()[::-1]):
        item["id"] = foto.id

    invalidar_zip(mural)
    db.session.commit()

    from services.log_service import log_foto_upload
    log_foto_upload(mural.nome_noivos, len(fotos_salvas))

    return jsonify({"ok": True, "fotos": fotos_salvas})


@admin_bp.route("/mural/<token>/fotos/upload-evento", methods=["POST"])
@login_required
def upload_fotos_evento(token):
    """Upload em massa (a pasta inteira do evento, milhares de fotos).
    Não gera thumbnail, não vira linha na tabela Foto - só salva em
    disco pra entrar no ZIP de download. O front manda em lotes de ~50
    (ver configuracoes.html) - cada requisição aqui processa só um lote.
    """
    mural = Mural.query.filter_by(token=token, fotografa_id=current_user.id).first_or_404()

    if "fotos" not in request.files:
        return jsonify({"ok": False, "erro": "Nenhuma foto enviada"}), 400

    arquivos = request.files.getlist("fotos")
    salvos = 0
    erros = []

    for arquivo in arquivos:
        try:
            salvar_foto_bruta(arquivo, mural)
            salvos += 1
        except ArquivoInvalido as e:
            erros.append(f"{arquivo.filename}: {e}")

    invalidar_zip(mural)
    db.session.commit()

    from services.log_service import log_evento
    log_evento("UPLOAD_EVENTO_LOTE", f"Mural: {mural.nome_noivos} - {salvos} salva(s), {len(erros)} erro(s)")

    return jsonify({"ok": True, "salvos": salvos, "erros": erros})


@admin_bp.route("/mural/<token>/fotos/<int:foto_id>", methods=["DELETE"])
@login_required
def remover_foto(token, foto_id):
    mural = Mural.query.filter_by(token=token, fotografa_id=current_user.id).first_or_404()
    foto = Foto.query.filter_by(id=foto_id, mural_id=mural.id).first_or_404()

    caminho_thumb = os.path.join(current_app.config["UPLOAD_FOLDER"], foto.arquivo_thumb)
    caminho_original = os.path.join(current_app.config["UPLOAD_FOLDER"], foto.arquivo_original)
    if os.path.exists(caminho_thumb):
        os.remove(caminho_thumb)
    if os.path.exists(caminho_original):
        os.remove(caminho_original)

    db.session.delete(foto)
    db.session.commit()
    invalidar_zip(mural)

    return jsonify({"ok": True})


@admin_bp.route("/mural/<token>/fotos/<int:foto_id>/crop", methods=["PUT"])
@login_required
def salvar_crop(token, foto_id):
    mural = Mural.query.filter_by(token=token, fotografa_id=current_user.id).first_or_404()
    foto = Foto.query.filter_by(id=foto_id, mural_id=mural.id).first_or_404()

    data = request.get_json() or {}
    if "crop_data" in data and data["crop_data"] is not None:
        if len(str(data["crop_data"])) > 2000:
            return jsonify({"ok": False, "erro": "Dados inválidos"}), 400
        foto.crop_data = data["crop_data"]
    if "posicao_grid" in data:
        foto.posicao_grid = data["posicao_grid"]
    if "tipo" in data:
        foto.tipo = data["tipo"]
    db.session.commit()

    return jsonify({"ok": True})