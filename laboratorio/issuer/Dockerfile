FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76 AS base

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY --chmod=0644 tokens.py .

FROM base AS emissor
COPY requirements.issuer.lock requirements.lock
RUN --mount=type=secret,id=guardiao_pip_ca \
    if [ -f /run/secrets/guardiao_pip_ca ]; then export PIP_CERT=/run/secrets/guardiao_pip_ca; fi; \
    python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r requirements.lock \
    && python -m pip check
COPY --chmod=0644 issuer.py keys.py ./
RUN install -d -o 10001 -g 10001 -m 700 /run/guardiao/private /dados \
    && install -d -o 10001 -g 10001 -m 755 /run/guardiao/public
USER 10001:10001
CMD ["python", "issuer.py"]

FROM base AS recurso
COPY requirements.resource.lock requirements.lock
RUN --mount=type=secret,id=guardiao_pip_ca \
    if [ -f /run/secrets/guardiao_pip_ca ]; then export PIP_CERT=/run/secrets/guardiao_pip_ca; fi; \
    python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r requirements.lock \
    && python -m pip check
COPY --chmod=0644 recurso.py .
USER 10001:10001
CMD ["python", "recurso.py"]
