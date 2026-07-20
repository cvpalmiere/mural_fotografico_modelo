r"""
Apaga fotos de murais mais antigos que N dias (padrao 15), pra nao
lotar o disco - a Mari faz 3 casamentos/mes com ~5000 fotos cada, entao
isso PRECISA rodar sozinho, nao da pra confiar em lembrar manualmente.

O que faz:
  - Acha murais com criado_em mais antigo que DIAS_RETENCAO
  - Apaga a pasta de uploads (fotos, thumbs, evento completo) e o zip
  - Apaga as linhas da tabela Foto
  - NAO apaga o mural em si (continua no dashboard como historico,
    só que sem fotos - a galeria publica mostra uma mensagem amigavel)

Roda manualmente:
    python limpar_fotos_antigas.py

Ou agendado (Windows, uma vez, como administrador):
    schtasks /create /tn "Limpeza Mural Mari" /tr "C:\caminho\venv\Scripts\python.exe C:\caminho\Mural_Mari\limpar_fotos_antigas.py" /sc daily /st 04:00
"""
import os
import shutil
from datetime import datetime, timedelta

from app import app
from config import Config
from models import db
from models.foto import Foto
from models.mural import Mural

DIAS_RETENCAO = int(os.getenv("DIAS_RETENCAO", 15))


def main():
    with app.app_context():
        limite = datetime.utcnow() - timedelta(days=DIAS_RETENCAO)
        murais_antigos = Mural.query.filter(Mural.criado_em < limite).all()

        if not murais_antigos:
            print(f"Nenhum mural mais antigo que {DIAS_RETENCAO} dias. Nada a fazer.")
            return

        for mural in murais_antigos:
            qtd_fotos = mural.fotos.count()

            pasta_mural = os.path.join(Config.UPLOAD_FOLDER, mural.token)
            if os.path.exists(pasta_mural):
                try:
                    shutil.rmtree(pasta_mural)
                except OSError as exc:
                    from services.log_service import error
                    error("LIMPEZA_ERRO", mural=mural.nome_noivos, erro=str(exc)[:500])

            caminho_zip = os.path.join(Config.ZIP_FOLDER, f"{mural.token}.zip")
            if os.path.exists(caminho_zip):
                os.remove(caminho_zip)

            Foto.query.filter_by(mural_id=mural.id).delete()
            mural.foto_capa = None
            mural.zip_status = "nao_iniciado"
            mural.zip_atualizado_em = None
            db.session.commit()

            print(f"Limpo: mural '{mural.nome_noivos}' (criado em {mural.criado_em.date()}) - {qtd_fotos} foto(s) removida(s)")

        print(f"\nConcluido - {len(murais_antigos)} mural(is) limpo(s).")


if __name__ == "__main__":
    main()