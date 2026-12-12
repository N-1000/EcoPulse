"""El chat no afirma datos en vivo ni ofrece series que sin ClickHouse no existen."""
from unittest.mock import patch

import pytest

from app.muaddib_client import tools
from app.routers import chat
from app.services import clickhouse_analytics as analytics


def _vaciar_caches():
    analytics._CACHE_MONTHLY.clear()
    analytics._CACHE_TRENDS.clear()
    chat._CACHE_DISPONIBLE.clear()


@pytest.fixture(autouse=True)
def _cache_vacia():
    _vaciar_caches()
    yield
    _vaciar_caches()


def _textos(valor):
    if isinstance(valor, str):
        yield valor
    elif isinstance(valor, dict):
        for v in valor.values():
            yield from _textos(v)
    elif isinstance(valor, list):
        for v in valor:
            yield from _textos(v)


def test_ningun_texto_fijo_del_chat_afirma_tiempo_real():
    textos = [*_textos(chat._RESPUESTAS), tools.ayuda_metodologia()]
    assert [t for t in textos if "tiempo real" in t.lower()] == []


def _preguntar(client, mensaje):
    return client.post("/api/chat/", json={"message": mensaje}).json()


# (mensaje, fragmento de la oferta, texto que tiene que seguir estando)
_OFERTAS = [
    ("calidad del aire mañana", "Te puedo mostrar la tendencia", "no tengo un modelo de pronóstico"),
    ("dame el reporte semanal", "Puedo mostrarte el histórico", "no genero reportes"),
    ("compara el aire de siloe con el de ciudad jardin", "Te puedo mostrar el estado", "desagregado"),
]


@pytest.mark.parametrize("mensaje,oferta,limite", _OFERTAS)
def test_sin_datos_no_ofrece_lo_que_no_existe(client, mensaje, oferta, limite):
    with patch.object(analytics, "ping", lambda: False):
        reply = _preguntar(client, mensaje)["reply"]
    assert limite in reply, reply
    assert oferta not in reply, reply


def _filas(sql, *_a, **_k):
    if "mes_num" in sql:
        return [{"mes_num": 9, "avg_pm25": 10.0, "cnt": 100}]
    return [{"hora": h, "avg_pm25": 10.0, "avg_co2": 430} for h in range(8)]


_NODO_EN_VIVO = {"id": "N1", "status": "activo", "measurements": {"ica": 40}}


@pytest.mark.parametrize("mensaje,oferta,limite", _OFERTAS)
def test_con_datos_la_oferta_se_mantiene(client, mensaje, oferta, limite):
    with patch.object(analytics, "ping", lambda: True), \
         patch.object(analytics, "query_rows", _filas), \
         patch.object(chat, "obtener_nodos_actuales", lambda: [_NODO_EN_VIVO]):
        reply = _preguntar(client, mensaje)["reply"]
    assert limite in reply, reply
    assert oferta in reply, reply


_SIN_MATCH = "¿cuál es la mejor receta de sancocho valluno?"


def _sugeridas(data):
    [accion] = [a for a in data["ai_actions"] if a["type"] == "suggest_options"]
    return [o["label"] for o in accion["payload"]["options"]]


def test_sin_datos_no_sugiere_la_tendencia(client):
    with patch.object(analytics, "ping", lambda: False):
        assert "Tendencia últimas 24h" not in _sugeridas(_preguntar(client, _SIN_MATCH))


def test_con_datos_sugiere_la_tendencia(client):
    with patch.object(analytics, "ping", lambda: True), patch.object(analytics, "query_rows", _filas):
        assert "Tendencia últimas 24h" in _sugeridas(_preguntar(client, _SIN_MATCH))


def test_ruta_sin_datos_no_promete_menor_ica(client):
    with patch.object(analytics, "ping", lambda: False):
        reply = _preguntar(client, "¿Qué ruta es más saludable para salir a correr?")["reply"]
    assert "menor ICA" not in reply, reply
    assert "Sin datos en vivo" in reply, reply


# Sin ClickHouse el ping tarda segundos y el chat no puede pagarlo en cada
# mensaje que escala: la disponibilidad se recuerda un rato.
def test_la_disponibilidad_no_se_consulta_en_cada_mensaje(client):
    pings = []

    def _ping():
        pings.append(1)
        return False

    with patch.object(analytics, "ping", _ping):
        _preguntar(client, _SIN_MATCH)
        _preguntar(client, _SIN_MATCH)
    assert len(pings) == 1
