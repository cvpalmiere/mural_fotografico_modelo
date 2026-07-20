import uuid


def gerar_token():
    return str(uuid.uuid4())


def token_existe(token, Mural):
    return Mural.query.filter_by(token=token).first() is not None