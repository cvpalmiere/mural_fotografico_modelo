from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import login_required, login_user, logout_user

from models import Fotografa
from services.log_service import log_login_falha, log_login_sucesso

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        senha = request.form.get("senha", "")
        fotografa = Fotografa.query.first()

        if fotografa is None:
            flash("Nenhuma conta configurada.")
            return render_template("login.html")

        if fotografa.esta_bloqueada:
            minutos = fotografa.minutos_restantes_bloqueio()
            flash(f"Conta bloqueada. Tente novamente em {minutos} min.")
            return render_template("login.html")

        if fotografa.verificar_senha(senha):
            fotografa.resetar_tentativas()
            login_user(fotografa)
            log_login_sucesso()
            return redirect(url_for("admin.dashboard"))

        max_tentativas = current_app.config["MAX_TENTATIVAS"]
        minutos_bloqueio = current_app.config["BLOQUEIO_MINUTOS"]
        fotografa.registrar_tentativa_falha(max_tentativas, minutos_bloqueio)
        log_login_falha(request.remote_addr)

        if fotografa.esta_bloqueada:
            flash(f"Senha incorreta. Conta bloqueada por {minutos_bloqueio} minutos.")
        else:
            restantes = max_tentativas - fotografa.tentativas_login
            flash(f"Senha incorreta. Voce tem mais {restantes} tentativa(s).")

    return render_template("login.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))