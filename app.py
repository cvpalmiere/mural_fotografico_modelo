import os
import uuid

from flask import Flask, abort, redirect, render_template, request, send_from_directory, session, url_for
from flask_login import LoginManager, current_user
from flask_migrate import Migrate
from flask_wtf import CSRFProtect
from werkzeug.security import generate_password_hash

from config import Config
from models import db
from models.fotografa import Fotografa
from routes.auth import auth_bp
from routes.admin import admin_bp
from routes.mural_publico import mural_bp

csrf = CSRFProtect()


def criar_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    csrf.init_app(app)

    login_manager = LoginManager()
    login_manager.login_view = "auth.login"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(Fotografa, int(user_id))

    @app.before_request
    def atribuir_request_id():
        request.request_id = str(uuid.uuid4())

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(mural_bp)

    Migrate(app, db)

    @app.route("/")
    def raiz():
        return render_template("landing.html")

    @app.route("/uploads/<path:caminho>")
    def uploads(caminho):
        partes = caminho.replace("\\", "/").split("/")
        token_mural = partes[0]

        if current_user.is_authenticated:
            return send_from_directory(app.config["UPLOAD_FOLDER"], caminho)

        if session.get(f"mural_{token_mural}"):
            return send_from_directory(app.config["UPLOAD_FOLDER"], caminho)

        abort(403)

    @app.after_request
    def security_headers(response):
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if not app.debug:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    with app.app_context():
        db.create_all()

        if not Fotografa.query.first():
            fotografa = Fotografa(
                nome="Fotografa",
                senha_hash=generate_password_hash(Config.SENHA_ADMIN),
            )
            db.session.add(fotografa)
            db.session.commit()

        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
        os.makedirs(Config.ZIP_FOLDER, exist_ok=True)

    return app


app = criar_app()

if __name__ == "__main__":
    app.run(debug=app.config["DEBUG"], threaded=True)

