"""Sin datos reales de ClickHouse la analítica no devuelve ninguna cifra (misma regla que EP-011).

Antes, la tendencia de 24h, la serie por sensor y el histórico mensual caían a
curvas fijas o sintéticas, y el chat las decía como si fueran mediciones.
"""
from unittest.mock import patch

import pytest

from app.muaddib_client import tools
from app.services import clickhouse_analytics as analytics


def _vaciar_caches():
    analytics._CACHE_MONTHLY.clear()
    analytics._CACHE_TRENDS.clear()
    analytics._CACHE_SENSOR_SERIE_DATA = None


@pytest.fixture(autouse=True)
def _cache_vacia():
    _vaciar_caches()
    yield
    _vaciar_caches()


def _falla(*_a, **_k):
    raise RuntimeError("timeout de ClickHouse")


_SIN_DATOS = {
    "ping_falla": (lambda: False, _falla),
    "consulta_falla": (lambda: True, _falla),
    "cero_filas": (lambda: True, lambda *_a, **_k: []),
}


@pytest.fixture(params=sorted(_SIN_DATOS))
def sin_datos(request):
    ping, query_rows = _SIN_DATOS[request.param]
    with patch.object(analytics, "ping", ping), patch.object(analytics, "query_rows", query_rows):
        yield


@pytest.mark.parametrize("metric,unit", [("24h", "ICA"), ("pm25", "µg/m³"), ("co2", "ppm")])
def test_tendencia_24h_sin_datos_va_vacia(sin_datos, metric, unit):
    assert analytics.get_24h_trends_clickhouse(metric) == {
        "metric": metric, "unit": unit, "labels": [], "green": [], "blue": [],
        "refValue": None, "refLabel": None, "max": None,
    }


def test_serie_por_sensor_sin_datos_va_vacia(sin_datos):
    assert analytics.get_serie_por_sensor() == {
        "sensors": [], "labels": [], "average": [],
        "refValue": None, "refLabel": None, "unit": "µg/m³",
    }


@pytest.mark.parametrize("year", ["2026", "2025"])
def test_historico_mensual_sin_datos_va_vacio(sin_datos, year):
    assert analytics.get_monthly_historical_clickhouse(year) == []


# --- el chat no afirma cifras ---

def _sin_cifras(texto: str) -> bool:
    return not any(c.isdigit() for c in texto.replace("24 horas", ""))


@pytest.mark.parametrize(
    "llamada,marca",
    [
        (lambda: tools.tendencia_calidad_aire("24h"), "últimas 24 horas"),
        (lambda: tools.tendencia_calidad_aire("mensual"), "mensual"),
        (tools.serie_por_sensor, "por sensor"),
    ],
    ids=["24h", "mensual", "serie_por_sensor"],
)
def test_herramientas_sin_datos_lo_dicen_y_no_dan_cifras(sin_datos, llamada, marca):
    texto = llamada()
    assert "No hay datos en vivo" in texto, texto
    assert marca in texto, texto
    assert _sin_cifras(texto), texto


@pytest.mark.parametrize(
    "mensaje",
    ["como ha variado el aire en las ultimas 24 horas", "dame el historico mensual de contaminacion"],
)
def test_chat_tendencia_sin_datos_no_afirma_cifras(client, mensaje):
    with patch.object(analytics, "ping", lambda: False):
        reply = client.post("/api/chat/", json={"message": mensaje}).json()["reply"]
    assert "No hay datos en vivo" in reply, reply
    assert _sin_cifras(reply), reply
