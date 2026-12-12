"""El patrón horario dice si viene de la consulta o de la foto del 2026-09-20.

La foto es real, pero no es de ahora: sin este dato la web la presentaba como
si la acabara de calcular ClickHouse.
"""
from unittest.mock import patch

import pytest

from app.services import clickhouse_analytics as analytics

_URL = "/api/v1/air-quality/hourly-pattern"


@pytest.fixture(autouse=True)
def _cache_vacia():
    analytics._CACHE_HOURLY_PATTERN = None
    yield
    analytics._CACHE_HOURLY_PATTERN = None


def _falla(*_a, **_k):
    raise RuntimeError("timeout de ClickHouse")


_SIN_CONSULTA = {
    "ping_falla": (lambda: False, _falla),
    "consulta_falla": (lambda: True, _falla),
    "menos_de_24_horas": (lambda: True, lambda *_a, **_k: [{"hora": 0, "avg_pm25": 1.0}]),
}


@pytest.mark.parametrize("caso", sorted(_SIN_CONSULTA))
def test_sin_consulta_responde_la_foto_y_lo_dice(client, caso):
    ping, query_rows = _SIN_CONSULTA[caso]
    with patch.object(analytics, "ping", ping), patch.object(analytics, "query_rows", query_rows):
        primera = client.get(_URL).json()
        cacheada = client.get(_URL).json()
    for cuerpo in (primera, cacheada):
        assert cuerpo["source"] == "foto"
        assert cuerpo["snapshotDate"] == "2026-09-20"
        assert cuerpo["hours"] == analytics._FALLBACK_HOURLY_PATTERN


def test_con_consulta_responde_consulta_sin_fecha_de_foto(client):
    filas = [{"hora": h, "avg_pm25": 20.0} for h in range(24)]
    with patch.object(analytics, "ping", lambda: True), \
         patch.object(analytics, "query_rows", lambda *_a, **_k: filas):
        cuerpo = client.get(_URL).json()
    assert cuerpo["source"] == "consulta"
    assert cuerpo["snapshotDate"] is None
    assert [h["avgPm25"] for h in cuerpo["hours"]] == [20.0] * 24
