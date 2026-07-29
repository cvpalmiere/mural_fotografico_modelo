r"""
Backup do banco (Mural_Fotografico.db) e dos arquivos (uploads/, zips/).

Roda manualmente:
    python backup_mural.py

Ou agendado (Windows, uma vez, no PowerShell como administrador):
    schtasks /create /tn "Backup Mural Fotografico" /tr "C:\caminho\para\venv\Scripts\python.exe C:\caminho\para\Mural_Fotografico\backup_mural.py" /sc daily /st 03:00

Guarda os ultimos 10 backups em backups/ e apaga os mais antigos
automaticamente, pra nao acumular disco pra sempre.
"""
import os
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
BACKUPS_DIR = BASE_DIR / "backups"
MANTER_ULTIMOS = 10


def backup_banco(destino: Path):
    """Usa a API de backup do proprio sqlite3 (mais seguro que copiar o
    arquivo .db direto - evita pegar o banco no meio de uma escrita)."""
    origem = sqlite3.connect(BASE_DIR / "Mural_Fotografico.db")
    copia = sqlite3.connect(destino / "Mural_Fotografico.db")
    with copia:
        origem.backup(copia)
    origem.close()
    copia.close()


def backup_arquivos(destino: Path):
    for pasta in ("uploads", "zips"):
        origem = BASE_DIR / pasta
        if origem.exists():
            shutil.copytree(origem, destino / pasta)


def backup_one_drive(destino: Path):
    """Copia o backup para a pasta do OneDrive, se existir."""
    one_drive = Path.home() / "OneDrive" / "Backups" / "Mural_Fotografico"
    if one_drive.exists():
        try:
            nome = destino.name
            destino_one = one_drive / nome
            shutil.copytree(destino, destino_one)
            print(f"  copiado para OneDrive: {destino_one}")
        except Exception as e:
            print(f"  AVISO: falha ao copiar para OneDrive: {e}")


def limpar_backups_antigos():
    backups = sorted(BACKUPS_DIR.iterdir(), key=lambda p: p.name, reverse=True)
    for antigo in backups[MANTER_ULTIMOS:]:
        shutil.rmtree(antigo, ignore_errors=True)
        print(f"  removido backup antigo: {antigo.name}")


def main():
    if not (BASE_DIR / "Mural_Fotografico.db").exists():
        print("Mural_Fotografico.db nao encontrado - nada pra fazer backup.")
        return

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    destino = BACKUPS_DIR / timestamp
    destino.mkdir(parents=True)

    print(f"Fazendo backup em backups/{timestamp}/ ...")
    backup_banco(destino)
    backup_arquivos(destino)
    backup_one_drive(destino)
    limpar_backups_antigos()
    print("Backup concluido.")


if __name__ == "__main__":
    main()

