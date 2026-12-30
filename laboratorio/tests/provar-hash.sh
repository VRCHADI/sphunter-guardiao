#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
    printf 'Uso: sh %s EMAIL_FICTICIO\n' "$0" >&2
    exit 2
fi

docker compose exec -T emissor python - "$1" <<'PY'
import sqlite3
import sys

from argon2 import Type, extract_parameters

email = sys.argv[1].strip().lower()
with sqlite3.connect("file:/dados/guardiao.sqlite3?mode=ro", uri=True) as db:
    linha = db.execute(
        """SELECT c.senha_hash,
                  EXISTS(SELECT 1 FROM passkeys p WHERE p.conta = c.id)
           FROM contas c WHERE c.email = ?""",
        (email,),
    ).fetchone()

if linha is None:
    sys.exit("Conta fictícia não encontrada. Crie-a na tela do laboratório.")

hash_salvo, passkey = linha
if hash_salvo:
    formato = "Argon2id" if extract_parameters(hash_salvo).type is Type.ID else "outro"
else:
    formato = "campo vazio"

print(f"Formato do campo senha_hash: {formato}")
print(f"Tamanho do campo senha_hash: {len(hash_salvo)} caracteres")
print("Passkey cadastrada:", "sim" if passkey else "não")
PY
