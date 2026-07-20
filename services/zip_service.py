import os
import threading
import zipfile
from datetime import datetime

from flask import current_app

from services.log_service import log_evento


def get_caminho_zip(mural):
    return os.path.join(current_app.config["ZIP_FOLDER"], f"{mural.token}.zip")


def get_pasta_evento_completo(mural, upload_folder):
    return os.path.join(upload_folder, mural.token, "evento_completo")


def _gerar_zip_sincrono(app, mural_id):
    from models import db
    from models.mural import Mural

    with app.app_context():
        mural = db.session.get(Mural, mural_id)
        if mural is None:
            return

        config = app.config
        caminho_zip = get_caminho_zip(mural)
        pasta_evento = get_pasta_evento_completo(mural, config["UPLOAD_FOLDER"])
        os.makedirs(config["ZIP_FOLDER"], exist_ok=True)

        mural.zip_status = "gerando"
        db.session.commit()

        try:
            arquivos_para_zipar = []

            if os.path.isdir(pasta_evento):
                for nome in os.listdir(pasta_evento):
                    caminho_absoluto = os.path.join(pasta_evento, nome)
                    if os.path.isfile(caminho_absoluto):
                        arquivos_para_zipar.append((caminho_absoluto, nome))

            if not arquivos_para_zipar:
                for foto in mural.fotos:
                    caminho_absoluto = os.path.join(config["UPLOAD_FOLDER"], foto.arquivo_original)
                    if os.path.exists(caminho_absoluto):
                        arquivos_para_zipar.append((caminho_absoluto, os.path.basename(caminho_absoluto)))

            if not arquivos_para_zipar:
                mural.zip_status = "erro"
                mural.zip_erro_mensagem = "Nenhuma foto encontrada em disco."
                db.session.commit()
                return

            with zipfile.ZipFile(caminho_zip, "w", zipfile.ZIP_DEFLATED) as zf:
                for caminho_absoluto, nome_no_zip in arquivos_para_zipar:
                    zf.write(caminho_absoluto, nome_no_zip)

            # Verifica integridade do ZIP gerado
            with zipfile.ZipFile(caminho_zip, "r") as zf_teste:
                if zf_teste.testzip() is not None:
                    raise zipfile.BadZipFile("ZIP corrompido detectado na verificacao.")

            mural.zip_status = "pronto"
            mural.zip_atualizado_em = datetime.utcnow()
            mural.zip_erro_mensagem = None
            db.session.commit()
            log_evento("ZIP_GERADO", f"Mural: {mural.nome_noivos} - {len(arquivos_para_zipar)} arquivo(s)")

        except Exception as exc:
            db.session.rollback()
            mural.zip_status = "erro"
            mural.zip_erro_mensagem = str(exc)[:255]
            db.session.commit()
            from services.log_service import log_erro_zip
            log_erro_zip(mural.nome_noivos, exc)


def iniciar_geracao_zip_background(mural):
    app = current_app._get_current_object()
    mural.zip_status = "gerando"
    from models import db
    db.session.commit()

    thread = threading.Thread(target=_gerar_zip_sincrono, args=(app, mural.id), daemon=True)
    thread.start()


def gerar_zip_sincrono_pequeno(mural):
    app = current_app._get_current_object()
    _gerar_zip_sincrono(app, mural.id)
    from models import db
    from models.mural import Mural
    db.session.refresh(mural)
    if mural.zip_status == "erro":
        raise FileNotFoundError(mural.zip_erro_mensagem or "Falha ao gerar ZIP.")
    return get_caminho_zip(mural)


def invalidar_zip(mural):
    caminho_zip = get_caminho_zip(mural)
    if os.path.exists(caminho_zip):
        os.remove(caminho_zip)
    mural.zip_status = "nao_iniciado"
    mural.zip_atualizado_em = None
    mural.zip_erro_mensagem = None