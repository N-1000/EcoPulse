"""Nada que venga de fuera del servidor se pega dentro del SQL, y no se consulta lo que no existe."""
from unittest.mock import patch

import pytest

from app.services import clickhouse_analytics as analytics

MALICIOSO = "x') OR 1=1 --"


@pytest.fixture(autouse=True)
def _cache_vacia():
    analytics._CACHE_SENSOR_SERIE_DATA = None
    analytics._CACHE_MONTHLY.clear()
    yield
    analytics._CACHE_SENSOR_SERIE_DATA = None
    analytics._CACHE_MONTHLY.clear()


def test_el_nombre_de_un_sensor_no_entra_en_el_texto_de_la_consulta():
    consultas = []

    def _filas(sql, parametros=None):
        consultas.append((sql, parametros))
        if "LIMIT 12" in sql:
            return [{"sensor_id": MALICIOSO, "lecturas": 20, "avg_pm25": 10.0}]
        return []

    with patch.object(analytics, "ping", lambda: True), patch.object(analytics, "query_rows", _filas):
        analytics.get_serie_por_sensor()
    sql, parametros = consultas[1]
    assert MALICIOSO not in sql
    assert parametros == {"sensores": [MALICIOSO]}


def test_un_anio_futuro_no_lanza_consulta_ni_ocupa_cache(client):
    def _no(*_a, **_k):
        raise AssertionError("no hay nada que consultar")

    with patch.object(analytics, "ping", lambda: True), patch.object(analytics, "query_rows", _no):
        respuestas = [client.get(f"/api/v1/air-quality/monthly-historical?year={y}") for y in (2090, 2100)]
    assert [(r.status_code, r.json()) for r in respuestas] == [(200, []), (200, [])]
    assert analytics._CACHE_MONTHLY == {}
