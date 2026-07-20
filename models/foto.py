from models import db


class Foto(db.Model):
    __tablename__ = "foto"

    id = db.Column(db.Integer, primary_key=True)
    mural_id = db.Column(db.Integer, db.ForeignKey("mural.id"), nullable=False)
    arquivo_thumb = db.Column(db.String(255), nullable=False)
    arquivo_original = db.Column(db.String(255), nullable=False)
    largura = db.Column(db.Integer, nullable=True)
    altura = db.Column(db.Integer, nullable=True)
    tipo = db.Column(db.String(10), nullable=False, default="todas")
    posicao_grid = db.Column(db.Integer, nullable=True)
    crop_data = db.Column(db.Text, nullable=True)
    ordem = db.Column(db.Integer, nullable=True)