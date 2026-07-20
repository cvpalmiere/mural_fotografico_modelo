from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash, check_password_hash

from models import db


class Mural(db.Model):
    __tablename__ = "mural"

    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(64), unique=True, nullable=False)
    nome_noivos = db.Column(db.String(200), nullable=False)
    tipo = db.Column(db.String(20), nullable=False, default="casamento")
    data_evento = db.Column(db.Date, nullable=True)
    mensagem = db.Column(db.Text, nullable=True)
    senha_hash = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="rascunho")
    grid_tamanho = db.Column(db.Integer, nullable=False, default=15)
    foto_capa = db.Column(db.String(255), nullable=True)
    criado_em = db.Column(db.DateTime, server_default=db.func.now())
    atualizado_em = db.Column(db.DateTime, server_default=db.func.now(), onupdate=db.func.now())
    fotografa_id = db.Column(db.Integer, db.ForeignKey("fotografa.id"), nullable=False)

    tentativas_senha = db.Column(db.Integer, default=0, nullable=False)
    bloqueado_ate = db.Column(db.DateTime, nullable=True)

    # --- Novo: geração de ZIP em background (necessário pra eventos com
    # milhares de fotos - gerar na hora, dentro da requisição, trava o
    # site inteiro enquanto compacta). ---
    # valores: 'nao_iniciado', 'gerando', 'pronto', 'erro'
    zip_status = db.Column(db.String(20), nullable=False, default="nao_iniciado")
    zip_atualizado_em = db.Column(db.DateTime, nullable=True)
    zip_erro_mensagem = db.Column(db.String(255), nullable=True)

    fotos = db.relationship("Foto", backref="mural", lazy="dynamic", cascade="all, delete-orphan")

    __table_args__ = (
        db.CheckConstraint("status IN ('rascunho', 'publicado')", name="ck_mural_status"),
    )

    def set_senha_casal(self, senha_texto_puro):
        self.senha_hash = generate_password_hash(senha_texto_puro)

    def verificar_senha(self, senha):
        return check_password_hash(self.senha_hash, senha)

    def is_publicado(self):
        return self.status == "publicado"

    def is_rascunho(self):
        return self.status == "rascunho"

    @property
    def esta_bloqueado(self):
        return bool(self.bloqueado_ate and self.bloqueado_ate > datetime.utcnow())

    def minutos_restantes_bloqueio(self):
        if not self.esta_bloqueado:
            return 0
        restante = self.bloqueado_ate - datetime.utcnow()
        return max(1, int(restante.total_seconds() // 60) + 1)

    def registrar_tentativa_falha(self, max_tentativas, minutos_bloqueio):
        self.tentativas_senha += 1
        if self.tentativas_senha >= max_tentativas:
            self.bloqueado_ate = datetime.utcnow() + timedelta(minutes=minutos_bloqueio)
        db.session.commit()

    def resetar_tentativas(self):
        self.tentativas_senha = 0
        self.bloqueado_ate = None
        db.session.commit()
