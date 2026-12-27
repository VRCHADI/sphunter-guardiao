import json
import os
import re
import secrets
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from flask import Flask, request
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import parse_authentication_credential_json
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from tokens import emitir, verificar


RP_ID = "localhost"
ORIGEM = "http://localhost:3000"
EMAIL = re.compile(r"[a-z0-9_+%-]+(?:\.[a-z0-9_+%-]+)*@[a-z0-9-]+(?:\.[a-z0-9-]+)+")
ENTRADA_INVALIDA = {"erro": "Informe e-mail válido e senha de 15 a 128 caracteres."}
CREDENCIAL_INVALIDA = {"erro": "Credencial inválida ou método indisponível para esta conta."}
PASSKEY_INVALIDA = {"erro": "Não foi possível verificar a passkey. Inicie uma nova tentativa."}
DESAFIO_TTL = 120


def credenciais():
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict) or dados.keys() != {"email", "senha"}:
        return None
    email, senha = dados["email"], dados["senha"]
    if not isinstance(email, str) or not isinstance(senha, str):
        return None
    email = email.strip()
    if not email.isascii() or len(email) > 254 or len(email.split("@", 1)[0]) > 64:
        return None
    email = email.lower()
    if not EMAIL.fullmatch(email) or not 15 <= len(senha) <= 128:
        return None
    try:
        return email, senha.encode("utf-8")
    except UnicodeEncodeError:
        return None


def prova():
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        return None
    desafio, credencial = dados.get("id"), dados.get("credencial")
    if not isinstance(desafio, str) or len(desafio) != 43 or not isinstance(credencial, dict):
        return None
    return desafio, credencial


def criar_app(banco, privada, publica, validade=300):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 16_384
    hasher = PasswordHasher()
    hash_ausente = hasher.hash(secrets.token_urlsafe(32))

    @contextmanager
    def db():
        with closing(sqlite3.connect(banco)) as conexao, conexao:
            conexao.row_factory = sqlite3.Row
            conexao.execute("PRAGMA foreign_keys = ON")
            yield conexao

    with db() as conexao:
        conexao.executescript("""
            CREATE TABLE IF NOT EXISTS contas (
                id TEXT PRIMARY KEY NOT NULL,
                email TEXT UNIQUE NOT NULL,
                senha_hash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS passkeys (
                conta TEXT PRIMARY KEY NOT NULL REFERENCES contas(id),
                credencial BLOB UNIQUE NOT NULL,
                chave_publica BLOB NOT NULL,
                contador INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS desafios (
                id TEXT PRIMARY KEY NOT NULL,
                operacao TEXT NOT NULL,
                conta TEXT REFERENCES contas(id),
                desafio BLOB NOT NULL,
                expira INTEGER NOT NULL
            );
        """)

    def token(conta, metodo):
        return {"token": emitir(privada, conta, metodo, validade), "expires_in": validade}

    def guardar_desafio(operacao, opcoes, conta=None):
        id_desafio = secrets.token_urlsafe(32)
        agora = int(time.time())
        with db() as conexao:
            conexao.execute("DELETE FROM desafios WHERE expira <= ?", (agora,))
            conexao.execute(
                "INSERT INTO desafios VALUES (?, ?, ?, ?, ?)",
                (id_desafio, operacao, conta, opcoes.challenge, agora + DESAFIO_TTL),
            )
        return {"id": id_desafio, "opcoes": json.loads(options_to_json(opcoes))}

    def consumir_desafio(operacao, id_desafio, conta=None):
        with db() as conexao:
            linha = conexao.execute(
                "DELETE FROM desafios WHERE id = ? AND operacao = ? AND conta IS ? "
                "AND expira > ? RETURNING desafio",
                (id_desafio, operacao, conta, int(time.time())),
            ).fetchone()
        return linha["desafio"] if linha else None

    def conta_para_ativar():
        claims = verificar(request.headers.get("Authorization"), publica, "enroll")
        if not claims or claims["metodo"] != "senha":
            return None
        with db() as conexao:
            return conexao.execute(
                "SELECT id FROM contas WHERE id = ? "
                "AND NOT EXISTS (SELECT 1 FROM passkeys WHERE conta = contas.id)",
                (claims["sub"],),
            ).fetchone()

    @app.post("/api/cadastro")
    def cadastro():
        dados = credenciais()
        if dados is None:
            return ENTRADA_INVALIDA, 400
        email, senha = dados
        with db() as conexao:
            gravado = conexao.execute(
                "INSERT INTO contas VALUES (?, ?, ?) ON CONFLICT(email) DO NOTHING",
                (uuid.uuid4().hex, email, hasher.hash(senha)),
            ).rowcount
        if not gravado:
            return {"erro": "E-mail já cadastrado."}, 409
        return {"cadastro": "criado"}, 201

    @app.post("/api/login")
    def login():
        dados = credenciais()
        if dados is None:
            return ENTRADA_INVALIDA, 400
        email, senha = dados
        with db() as conexao:
            conta = conexao.execute(
                "SELECT id, senha_hash, EXISTS (SELECT 1 FROM passkeys WHERE conta = contas.id) "
                "AS usa_passkey FROM contas WHERE email = ?",
                (email,),
            ).fetchone()
        permite_senha = conta is not None and not conta["usa_passkey"]
        try:
            hasher.verify(conta["senha_hash"] if permite_senha else hash_ausente, senha)
        except VerifyMismatchError:
            return CREDENCIAL_INVALIDA, 401
        if not permite_senha:
            return CREDENCIAL_INVALIDA, 401
        return token(conta["id"], "senha")

    @app.post("/api/passkey/ativar/opcoes")
    def opcoes_ativacao():
        conta = conta_para_ativar()
        if conta is None:
            return CREDENCIAL_INVALIDA, 403
        opcoes = generate_registration_options(
            rp_id=RP_ID,
            rp_name="Guardião",
            user_id=bytes.fromhex(conta["id"]),
            user_name=f"guardiao-{conta['id'][:12]}",
            user_display_name="Conta Guardião",
            authenticator_selection=AuthenticatorSelectionCriteria(
                resident_key=ResidentKeyRequirement.REQUIRED,
                user_verification=UserVerificationRequirement.REQUIRED,
            ),
        )
        return guardar_desafio("ativar", opcoes, conta["id"])

    @app.post("/api/passkey/ativar/confirmar")
    def confirmar_ativacao():
        conta = conta_para_ativar()
        if conta is None:
            return CREDENCIAL_INVALIDA, 403
        dados = prova()
        if dados is None:
            return PASSKEY_INVALIDA, 400
        id_desafio, credencial = dados
        desafio = consumir_desafio("ativar", id_desafio, conta["id"])
        if desafio is None:
            return PASSKEY_INVALIDA, 400
        try:
            verificada = verify_registration_response(
                credential=credencial,
                expected_challenge=desafio,
                expected_rp_id=RP_ID,
                expected_origin=ORIGEM,
                require_user_verification=True,
            )
        except (WebAuthnException, ValueError, TypeError):
            return PASSKEY_INVALIDA, 400
        with db() as conexao:
            gravado = conexao.execute(
                "INSERT INTO passkeys VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING",
                (conta["id"], verificada.credential_id, verificada.credential_public_key,
                 verificada.sign_count),
            ).rowcount
            if gravado:
                conexao.execute("UPDATE contas SET senha_hash = '' WHERE id = ?", (conta["id"],))
        if not gravado:
            return PASSKEY_INVALIDA, 409
        return token(conta["id"], "passkey"), 201

    @app.post("/api/passkey/entrar/opcoes")
    def opcoes_entrada():
        opcoes = generate_authentication_options(
            rp_id=RP_ID, user_verification=UserVerificationRequirement.REQUIRED
        )
        return guardar_desafio("entrar", opcoes)

    @app.post("/api/passkey/entrar/confirmar")
    def confirmar_entrada():
        dados = prova()
        if dados is None:
            return PASSKEY_INVALIDA, 400
        id_desafio, credencial = dados
        desafio = consumir_desafio("entrar", id_desafio)
        if desafio is None:
            return PASSKEY_INVALIDA, 400
        try:
            requisicao = parse_authentication_credential_json(credencial)
            with db() as conexao:
                chave = conexao.execute(
                    "SELECT * FROM passkeys WHERE credencial = ?", (requisicao.raw_id,)
                ).fetchone()
            if chave is None or requisicao.response.user_handle != bytes.fromhex(chave["conta"]):
                return PASSKEY_INVALIDA, 401
            verificada = verify_authentication_response(
                credential=requisicao,
                expected_challenge=desafio,
                expected_rp_id=RP_ID,
                expected_origin=ORIGEM,
                credential_public_key=chave["chave_publica"],
                credential_current_sign_count=chave["contador"],
                require_user_verification=True,
            )
        except (WebAuthnException, ValueError, TypeError):
            return PASSKEY_INVALIDA, 401
        with db() as conexao:
            atualizado = conexao.execute(
                "UPDATE passkeys SET contador = ? WHERE credencial = ? AND contador = ?",
                (verificada.new_sign_count, requisicao.raw_id, chave["contador"]),
            ).rowcount
        if not atualizado:
            return PASSKEY_INVALIDA, 409
        return token(chave["conta"], "passkey")

    @app.get("/interno/pronto")
    def prontidao():
        return {"status": "pronto"}

    @app.errorhandler(413)
    def limite(_erro):
        return {"erro": "Requisição acima de 16 KiB."}, 413

    return app


def executar():
    from py_eureka_client import eureka_client
    from waitress import serve

    privada = Path("/run/guardiao/private/assinatura.pem").read_bytes()
    publica = Path("/run/guardiao/public/assinatura.pem").read_bytes()
    app = criar_app("/dados/guardiao.sqlite3", privada, publica, int(os.getenv("TOKEN_TTL", "300")))
    eureka_client.init(
        eureka_server="http://discovery:8761/eureka/",
        app_name="guardiao-emissor",
        instance_host="emissor",
        instance_port=5000,
        renewal_interval_in_secs=10,
        duration_in_secs=30,
        should_discover=False,
    )
    serve(app, host="0.0.0.0", port=5000, threads=4)


if __name__ == "__main__":
    executar()
