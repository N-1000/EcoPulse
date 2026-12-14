"""Lo lento que hace el chat (noticias, ClickHouse) no puede frenar al resto del servicio.

Las herramientas son síncronas: ejecutadas dentro del handler `async` detienen
el event loop y ningún otro request avanza hasta que terminan.
"""
import asyncio
import threading
from unittest.mock import patch

import httpx
import pytest

from app.db import clickhouse
from app.muaddib_client import tools
from app.routers import chat
from app.services import news_service

_NOTICIA = [{"title": "t", "source": "s", "url": "https://example.org/n"}]


class _Lenta:
    """Función bloqueante que no vuelve hasta que la prueba la suelta (o a los 5 s)."""

    def __init__(self, valor):
        self.valor = valor
        self.empezo = threading.Event()
        self.soltar = threading.Event()
        self.la_soltaron: bool | None = None

    def __call__(self, *_a, **_k):
        self.empezo.set()
        self.la_soltaron = self.soltar.wait(timeout=5)
        return self.valor


async def _health_mientras_chatea(app, mensaje: str, lenta: _Lenta) -> tuple[int, int]:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as http:
        pedido = asyncio.create_task(http.post("/api/chat/", json={"message": mensaje}))
        while not lenta.empezo.is_set() and not pedido.done():
            await asyncio.sleep(0.01)
        salud = await http.get("/health")
        lenta.soltar.set()
        return salud.status_code, (await pedido).status_code


@pytest.mark.parametrize(
    "modulo,atributo,valor,mensaje",
    [
        (tools, "fetch_live_cali_news", _NOTICIA, "noticias ambientales"),
        # Sin capacidad de pronóstico: comprueba con _hay qué puede ofrecer.
        (chat, "_hay", False, "cómo va a estar el aire mañana"),
    ],
    ids=["herramienta", "comprobacion_de_ofertas"],
)
def test_health_responde_con_el_chat_ocupado(client, modulo, atributo, valor, mensaje):
    lenta = _Lenta(valor)
    with patch.object(modulo, atributo, lenta), patch("app.main.ping", lambda: False):
        estados = asyncio.run(_health_mientras_chatea(client.app, mensaje, lenta))
    assert lenta.empezo.is_set(), "el mensaje no llegó a la función lenta"
    assert lenta.la_soltaron is True, "/health esperó a que terminara el chat"
    assert estados == (200, 200)


@pytest.fixture
def _noticias_sin_cache():
    news_service._CACHE_TIMESTAMP, news_service._CACHED_NEWS = 0.0, []
    yield
    news_service._CACHE_TIMESTAMP, news_service._CACHED_NEWS = 0.0, []


class _FeedVacio:
    def __enter__(self):
        return self

    def __exit__(self, *_a):
        return False

    def read(self):
        return b"<rss><channel></channel></rss>"


def _rss_caido(*_a, **_k):
    raise OSError("sin red")


@pytest.mark.parametrize("urlopen", [_rss_caido, lambda *_a, **_k: _FeedVacio()], ids=["fallo", "vacio"])
def test_noticias_cachea_tambien_el_resultado_vacio(_noticias_sin_cache, urlopen):
    pedidos = []

    def _contar(*a, **k):
        pedidos.append(1)
        return urlopen(*a, **k)

    with patch.object(news_service.urllib.request, "urlopen", _contar):
        assert [news_service.fetch_live_cali_news() for _ in range(3)] == [[], [], []]
    assert len(pedidos) == 1


def test_el_cliente_clickhouse_no_espera_la_conexion_de_mas():
    # Solo se guarda el timeout: los demás argumentos llevan las credenciales del
    # entorno y pytest los imprimiría si el test fallara.
    visto = []
    with patch.object(clickhouse.clickhouse_connect, "get_client", lambda **k: visto.append(k.get("connect_timeout"))):
        clickhouse._build_client()
    assert visto[0] is not None and visto[0] <= 3
