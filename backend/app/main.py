# ===================================================
# ECOPULSE 2026 - Punto de entrada FastAPI
# Inteligencia Ambiental Urbana · Cali - Valle del Cauca
# ===================================================
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler

from app.core.config import get_settings
from app.core.limiter import limiter
from app.db.clickhouse import ping
from app.muaddib_client.loader import iniciar_router
from app.routers import meta, nodes, routing, air_quality, chat, news

logger = logging.getLogger(__name__)

# La validación corre antes del límite por IP: sin tope, un cuerpo de 60 KB
# devolvía megabytes de errores.
MAX_ERRORES = 10


def _sin_query_string(record: logging.LogRecord) -> bool:
    """El log de acceso ya lleva la IP: sin esto llevaba además las coordenadas pedidas."""
    if isinstance(record.args, tuple) and len(record.args) == 5:
        cliente, metodo, ruta, version, estado = record.args
        record.args = (cliente, metodo, str(ruta).split("?", 1)[0], version, estado)
    return True


logging.getLogger("uvicorn.access").addFilter(_sin_query_string)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Config y modelo de MuadDib se cargan una sola vez acá, no por request.
    # Si CUALQUIER cosa de MuadDib falla al cargar (config rota, esquema de
    # herramienta inválido, acción declarada sin herramienta registrada,
    # etc.), se deshabilita SOLO el chat -- el resto del servicio (mapa,
    # tendencias, noticias) no depende de MuadDib y tiene que levantar
    # igual. chat.py ya maneja app.state.muaddib_router is None con una
    # respuesta degradada, no revienta.
    try:
        app.state.muaddib_router = iniciar_router()
    except Exception:
        logger.exception("MuadDib no pudo inicializar -- el chat queda deshabilitado, el resto del servicio sigue")
        app.state.muaddib_router = None
    yield


settings = get_settings()

# /docs, /redoc y /openapi.json son un mapa de la API: mismo interruptor que los
# demás endpoints de desarrollo. El healthcheck del deploy usa /health/ready.
_documentar = settings.enable_dev_endpoints

app = FastAPI(
    title="EcoPulse API",
    docs_url="/docs" if _documentar else None,
    redoc_url="/redoc" if _documentar else None,
    openapi_url="/openapi.json" if _documentar else None,
    description="Backend de Inteligencia Ambiental Urbana. Consume la capa Silver "
    "(tangara_plata) para sensores en vivo y la capa Oro (tangara_oro) para analíticas.",
    version="0.1.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


@app.exception_handler(RequestValidationError)
async def _entrada_invalida(_request: Request, exc: RequestValidationError) -> JSONResponse:
    """422 con dónde y por qué, sin `input` ni `ctx`.

    El handler por defecto devuelve el valor recibido; con NaN o un sustituto
    suelto (\ud800) no se puede serializar y la respuesta salía como 500.
    """
    errores = [{"type": e["type"], "loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()[:MAX_ERRORES]]
    return JSONResponse(status_code=422, content={"detail": errores})

app.include_router(chat.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if settings.enable_dev_endpoints:
    logger.warning("ENABLE_DEV_ENDPOINTS=true -- /api/meta/* expuesto (navegador de esquema de ClickHouse, sin auth)")
    app.include_router(meta.router)
app.include_router(nodes.router)
app.include_router(routing.router)
app.include_router(air_quality.router)
app.include_router(news.router)


@app.get("/health", tags=["salud"])
def health() -> dict[str, object]:
    """Estado del backend y de la conexión a ClickHouse."""
    db_ok = ping()
    return {
        "status": "ok" if db_ok else "degraded",
        "clickhouse": "conectado" if db_ok else "sin conexión",
        "database": settings.clickhouse_database,
    }


@app.get("/health/ready", tags=["salud"])
def readiness(request: Request) -> JSONResponse:
    """
    Readiness de MuadDib (el chat), no solo si el proceso levantó.

    Uvicorn no acepta conexiones hasta que el lifespan termina, así que
    esto no cubre una carrera contra requests durante esos ~9s de arranque
    en este proceso único -- pero sí le da al harness de carga (o a un
    orquestador con múltiples workers) una señal confiable para esperar
    antes de mandar tráfico real, y sirve para ver en cualquier momento
    si el chat quedó degradado o deshabilitado, no solo al arrancar.

    503 si el modelo de embeddings no cargó (Nivel 1 inactivo) o si
    MuadDib no inicializó -- 200 solo cuando está completamente listo.

    nivel2_configurado: si hay ANTHROPIC_API_KEY cargada. Antes de esto,
    sin API key el chat daba 200/ready=True igual (Nivel 0/1 funcionan),
    pero el 100% de las escaladas caían en fallback_seguro sin que ningún
    chequeo de salud lo viera -- hallazgo 2 del reporte interno del corpus de chat (no publicado).
    """
    motor = getattr(request.app.state, "muaddib_router", None)
    if motor is None:
        return JSONResponse(
            status_code=503, content={"ready": False, "muaddib": "deshabilitado", "nivel2_configurado": False}
        )
    if motor.canonical_data is None:
        return JSONResponse(
            status_code=503,
            content={"ready": False, "muaddib": "degradado (solo Nivel 0)", "nivel2_configurado": bool(motor.api_key)},
        )
    return JSONResponse(
        status_code=200, content={"ready": True, "muaddib": "listo", "nivel2_configurado": bool(motor.api_key)}
    )
