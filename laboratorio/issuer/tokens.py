import time

import jwt


EMISSOR = "urn:sphunter:guardiao:issuer"
AUDIENCIA = "urn:sphunter:guardiao:gateway"


def emitir(chave, conta, metodo, validade):
    agora = int(time.time())
    escopo = "session operacao" if metodo == "passkey" else "session enroll"
    return jwt.encode(
        {
            "iss": EMISSOR,
            "aud": AUDIENCIA,
            "sub": conta,
            "iat": agora,
            "exp": agora + validade,
            "scope": escopo,
            "metodo": metodo,
        },
        chave,
        algorithm="RS256",
    )


def verificar(cabecalho, chave, escopo):
    tipo, _, token = (cabecalho or "").partition(" ")
    if tipo.lower() != "bearer" or not token:
        return None
    try:
        claims = jwt.decode(
            token,
            chave,
            algorithms=["RS256"],
            audience=AUDIENCIA,
            issuer=EMISSOR,
            options={"require": ["exp", "iat", "iss", "aud", "sub", "scope", "metodo"]},
        )
    except jwt.InvalidTokenError:
        return None
    permissoes = claims["scope"]
    if not isinstance(permissoes, str) or escopo not in permissoes.split():
        return None
    return claims
