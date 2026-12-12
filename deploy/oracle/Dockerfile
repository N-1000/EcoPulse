# ===================================================
# EcoPulse -- backend de la demo pública en una VM Ampere A1 (ARM, aarch64)
# de Oracle Cloud Always Free. Se construye EN la VM (arranque.sh), así que
# la imagen sale nativa para aarch64 sin emulación.
#
# MuadDib corre real (Nivel 0 + Nivel 1 con torch CPU), SIN ANTHROPIC_API_KEY:
# toda escalada a Nivel 2 cae en fallback_seguro con motivo api_key_ausente.
# Sin ClickHouse: los nodos salen "inactivo".
#
# MuadDib es privado: se instala con el secreto de build GITHUB_TOKEN, que va
# por variables GIT_CONFIG_* de UN solo RUN y no queda en ninguna capa.
# ===================================================
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -u 1000 app
USER app
ENV HOME=/home/app \
    PATH=/home/app/.local/bin:$PATH \
    HF_HOME=/home/app/.cache/huggingface \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /home/app/backend

# torch CPU antes que nada. El índice cpu de PyTorch tiene ruedas aarch64;
# si lo resolviera sentence-transformers desde PyPI en x86 bajaría la de CUDA.
# Versiones fijas (constraints.txt, las de backend/.venv): la paridad de
# decisiones (README) depende de ellas.
COPY --chown=app deploy/oracle/constraints.txt .
RUN pip install --no-cache-dir --user -c constraints.txt torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu

COPY --chown=app backend/requirements.txt .
RUN --mount=type=secret,id=GITHUB_TOKEN,mode=0444,required=true \
    GIT_CONFIG_COUNT=1 \
    GIT_CONFIG_KEY_0="url.https://x-access-token:$(cat /run/secrets/GITHUB_TOKEN)@github.com/.insteadOf" \
    GIT_CONFIG_VALUE_0="https://github.com/" \
    pip install --no-cache-dir --user -c constraints.txt -r requirements.txt

# El modelo queda dentro de la imagen: el arranque no depende de la red.
# Misma revisión fijada que usa load_model(): con HF_HUB_OFFLINE=1 tiene que
# estar en la caché esa revisión exacta, no la que apunte "main" hoy.
RUN python -c "from intent_router.embeddings import MODEL_DEFAULT, MODEL_REVISION; from sentence_transformers import SentenceTransformer; SentenceTransformer(MODEL_DEFAULT, revision=MODEL_REVISION)"

COPY --chown=app backend/app ./app

ENV HF_HUB_OFFLINE=1

# Topología fija: el contenedor corre con --network host y uvicorn escucha
# solo en 127.0.0.1, así que el único que le llega es Caddy, en la misma VM.
# Por eso se confía en X-Forwarded-For solo si el peer TCP es 127.0.0.1.
# Los flags van explícitos aunque uvicorn 0.34 ya traiga esos defaults: el
# default de --forwarded-allow-ips se puede cambiar con la variable de entorno
# FORWARDED_ALLOW_IPS, y el flag explícito le gana.
# --workers 1: slowapi guarda los contadores en memoria del proceso; con N
# workers el límite real sería N veces 20/min.
# tests/test_limite_detras_de_proxy.py lee esta línea CMD y la ejecuta.
CMD ["uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--workers", "1", "--proxy-headers", "--forwarded-allow-ips", "127.0.0.1"]
