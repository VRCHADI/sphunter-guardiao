from pathlib import Path

from flask import Flask, request
from waitress import serve

from tokens import verificar


app = Flask(__name__)


@app.get("/interno/missao")
def consultar_missao():
    chave = Path("/run/guardiao/public/assinatura.pem").read_bytes()
    claims = verificar(request.headers.get("Authorization"), chave, "operacao")
    if claims is None or claims["metodo"] != "passkey":
        return {"erro": "A operação exige autenticação com passkey."}, 403
    return {"missao": "O Guardião", "situacao": "Acesso liberado"}


@app.get("/interno/pronto")
def prontidao():
    return {"status": "pronto"}


if __name__ == "__main__":
    serve(app, host="0.0.0.0", port=5001, threads=4)
