FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.lock .
RUN --mount=type=secret,id=guardiao_pip_ca \
    if [ -f /run/secrets/guardiao_pip_ca ]; then export PIP_CERT=/run/secrets/guardiao_pip_ca; fi; \
    python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r requirements.lock \
    && python -m pip check
COPY --chmod=0644 app.py .
COPY --chown=10001:10001 tests/ tests/
RUN install -d -o 10001 -g 10001 -m 700 /app/instance
USER 10001:10001
CMD ["python", "-m", "flask", "--app", "app:create_app", "run", "--host=0.0.0.0", "--port=5000"]
