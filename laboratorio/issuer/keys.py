import os
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def preparar_chaves():
    privada = Path("/run/guardiao/private/assinatura.pem")
    publica = Path("/run/guardiao/public/assinatura.pem")
    if privada.exists():
        chave = serialization.load_pem_private_key(privada.read_bytes(), password=None)
    else:
        chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        with open(privada, "xb", opener=arquivo_privado) as arquivo:
            arquivo.write(chave.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            ))
    publica.write_bytes(chave.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ))


def arquivo_privado(caminho, flags):
    return os.open(caminho, flags, 0o600)


if __name__ == "__main__":
    preparar_chaves()
