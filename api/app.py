import re
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from flask import Flask, request, session


ATOMO_EMAIL = r"[a-z0-9!#$%&'*+/=?^_\x60{|}~-]+"
ROTULO_DOMINIO = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
EMAIL = re.compile(rf"{ATOMO_EMAIL}(?:\.{ATOMO_EMAIL})*@{ROTULO_DOMINIO}(?:\.{ROTULO_DOMINIO})+")
ERRO_ENTRADA = "Informe e-mail válido e senha de 12 a 128 caracteres em JSON."
ERRO_CREDENCIAIS = "Credenciais inválidas."


def credenciais():
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict) or dados.keys() != {"email", "senha"}:
        return None

    email = dados["email"]
    senha = dados["senha"]
    if not isinstance(email, str) or not isinstance(senha, str):
        return None

    email = email.strip()
    if not email.isascii() or len(email) > 254 or len(email.split("@", 1)[0]) > 64:
        return None
    email = email.lower()
    if not EMAIL.fullmatch(email) or not 12 <= len(senha) <= 128:
        return None

    try:
        return email, senha.encode("utf-8")
    except UnicodeEncodeError:
        return None


def create_app(database=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=secrets.token_hex(32),
        MAX_CONTENT_LENGTH=4096,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )

    banco = Path(database) if database is not None else Path(app.instance_path) / "guardiao.sqlite3"
    banco.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(banco)) as conexao, conexao:
        conexao.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                email TEXT PRIMARY KEY NOT NULL,
                senha_hash TEXT NOT NULL
            )
        """)

    hasher = PasswordHasher()
    # Também roda a verificação Argon2 quando o e-mail é desconhecido.
    hash_ausente = hasher.hash(secrets.token_urlsafe(32))

    @app.post("/cadastro")
    def cadastro():
        dados = credenciais()
        if dados is None:
            return {"erro": ERRO_ENTRADA}, 400

        email, senha = dados
        senha_hash = hasher.hash(senha)
        with closing(sqlite3.connect(banco)) as conexao, conexao:
            resultado = conexao.execute(
                "INSERT INTO usuarios (email, senha_hash) VALUES (?, ?) "
                "ON CONFLICT(email) DO NOTHING",
                (email, senha_hash),
            )
            inserido = resultado.rowcount == 1
        if not inserido:
            return {"erro": "E-mail já cadastrado."}, 409
        return {"email": email}, 201

    @app.post("/login")
    def login():
        dados = credenciais()
        if dados is None:
            return {"erro": ERRO_ENTRADA}, 400

        email, senha = dados
        with closing(sqlite3.connect(banco)) as conexao:
            usuario = conexao.execute(
                "SELECT senha_hash FROM usuarios WHERE email = ?", (email,)
            ).fetchone()

        try:
            hasher.verify(usuario[0] if usuario else hash_ausente, senha)
        except VerifyMismatchError:
            return {"erro": ERRO_CREDENCIAIS}, 401
        if usuario is None:
            return {"erro": ERRO_CREDENCIAIS}, 401

        session.clear()
        session["email"] = email
        return {"email": email}

    @app.get("/sessao")
    def consultar_sessao():
        email = session.get("email")
        if email is None:
            return {"erro": "Autenticação necessária."}, 401
        return {"email": email}

    @app.errorhandler(413)
    def corpo_grande(_erro):
        return {"erro": "O corpo da requisição excede 4096 bytes."}, 413

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
