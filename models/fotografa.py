from datetime import datetime, timedelta

from flask_login import UserMixin
from werkzeug.security import check_password_hash

from models import db


class Fotografa(UserMixin, db.Model):
    __tablename__ = "fotografa"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False, default="Fotografa")
    senha_hash = db.Column(db.String(255), nullable=False)
    criado_em = db.Column(db.DateTime, server_default=db.func.now())

    tentativas_login = db.Column(db.Integer, default=0, nullable=False)
    bloqueado_ate = db.Column(db.DateTime, nullable=True)

    def verificar_senha(self, senha):
        return check_password_hash(self.senha_hash, senha)

    @property
    def esta_bloqueada(self):
        return bool(self.bloqueado_ate and self.bloqueado_ate > datetime.utcnow())

    def minutos_restantes_bloqueio(self):
        if not self.esta_bloqueada:
            return 0
        restante = self.bloqueado_ate - datetime.utcnow()
        return max(1, int(restante.total_seconds() // 60) + 1)

    def registrar_tentativa_falha(self, max_tentativas, minutos_bloqueio):
        self.tentativas_login += 1
        if self.tentativas_login >= max_tentativas:
            self.bloqueado_ate = datetime.utcnow() + timedelta(minutes=minutos_bloqueio)
        db.session.commit()

    def resetar_tentativas(self):
        self.tentativas_login = 0
        self.bloqueado_ate = None
        db.session.commit()
