# ===================================================
# EcoPulse -- demo pública del backend en un Hugging Face Space (Docker).
#
# MuadDib corre real (Nivel 0 reglas + Nivel 1 embeddings), SIN
# ANTHROPIC_API_KEY: toda escalada a Nivel 2 cae en fallback_seguro con
# motivo "api_key_ausente", visible en la traza. Sin ClickHouse: los nodos
# salen "inactivo" (no se sirven datos mock como si fueran en vivo).
#
# MuadDib es un repo privado: se instala con el secreto de build
# GITHUB_TOKEN (Settings del Space -> Variables and secrets). El token va
# por variables GIT_CONFIG_* de UN solo RUN: no se escribe en ningún
# archivo y no queda en ninguna capa de la imagen.
# ===================================================
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

# HF Spaces corre el contenedor con UID 1000.
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    HF_HOME=/home/user/.cache/huggingface \
    PYTHONUNBUFFERED=1
WORKDIR /home/user/app

# torch solo CPU antes que nada: si lo resuelve sentence-transformers,
# baja la rueda con CUDA (~2 GB) que acá no sirve.
RUN pip install --no-cache-dir --user torch --index-url https://download.pytorch.org/whl/cpu

COPY --chown=user backend/requirements.txt .
RUN --mount=type=secret,id=GITHUB_TOKEN,mode=0444,required=true \
    GIT_CONFIG_COUNT=1 \
    GIT_CONFIG_KEY_0="url.https://x-access-token:$(cat /run/secrets/GITHUB_TOKEN)@github.com/.insteadOf" \
    GIT_CONFIG_VALUE_0="https://github.com/" \
    pip install --no-cache-dir --user -r requirements.txt

# El modelo de embeddings queda dentro de la imagen: el arranque no
# depende de la red y el lifespan no tarda en descargar.
RUN python -c "from intent_router.embeddings import MODEL_DEFAULT; from sentence_transformers import SentenceTransformer; SentenceTransformer(MODEL_DEFAULT)"

COPY --chown=user backend/app ./app

ENV HF_HUB_OFFLINE=1 \
    EXPONER_TRAZA_MUADDIB=true \
    ENABLE_DEV_ENDPOINTS=false \
    ECOPULSE_DEMO_DATA=false \
    CORS_ORIGINS=https://n-1000.github.io

EXPOSE 7860
# Sin --proxy-headers: detrás del proxy de HF todos los visitantes comparten
# la IP del proxy, así que el límite de 20/min de /api/chat/ es GLOBAL para
# la demo (ver core/limiter.py). Aceptable para una demo; no confiar en
# X-Forwarded-For sin conocer las IPs del proxy.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
