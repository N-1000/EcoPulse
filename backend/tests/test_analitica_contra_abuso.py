"""Los GET de analítica disparan agregaciones sobre millones de filas: el costo lo controla el servidor.

`year` era texto libre usado como clave de caché (cada variante del mismo año
era una consulta nueva), no había límite por IP y con la caché vencida cada
pedido concurrente lanzaba su propia consulta.
"""
import threading
import time
from unittest.mock import patch

import pytest

from app.core.limiter import limiter
from app.services import clickhouse_analytics as analytics

BASE = "/api/v1/air-quality"


def _vaciar():
    analytics._CACHE_MONTHLY.clear()
    analytics._CACHE_TRENDS.clear()
    analytics._CACHE_SENSOR_SERIE_DATA = None
    analytics._CACHE_HOURLY_PATTERN = None


@pytest.fixture(autouse=True)
def _cache_vacia():
    _vaciar()
    yield
    _vaciar()


@pytest.mark.parametrize("year", ["abc", "2026.5", "1999", "3000", "2026' OR 1=1", ""])
def test_year_que_no_es_un_anio_razonable_se_rechaza(client, year):
    assert client.get(f"{BASE}/monthly-historical", params={"year": year}).status_code == 422


def test_variantes_del_mismo_anio_comparten_la_cache(client):
    consultas = []

    def _filas(*_a, **_k):
        consultas.append(1)
        return [{"mes_num": 1, "avg_pm25": 10.0, "cnt": 5}]

    with patch.object(analytics, "ping", lambda: True), patch.object(analytics, "query_rows", _filas):
        for year in ("2026", "02026", " 2026", "+2026"):
            assert client.get(f"{BASE}/monthly-historical", params={"year": year}).status_code == 200
    assert len(consultas) == 1
    assert list(analytics._CACHE_MONTHLY) == [2026]


@pytest.mark.parametrize("ruta", ["monthly-historical", "trends-24h", "serie-por-sensor", "hourly-pattern"])
def test_hay_limite_por_ip_y_deja_usar_la_web(client, ruta):
    limiter.reset()
    limiter.enabled = True
    try:
        estados = [client.get(f"{BASE}/{ruta}").status_code for _ in range(200)]
    finally:
        limiter.enabled = False
        limiter.reset()
    # Una carga de la web pide cada ruta una vez; con varias pestañas o varios
    # visitantes tras la misma IP, 60 por minuto tienen que pasar sin problema.
    assert estados[:60] == [200] * 60
    assert 429 in estados


@pytest.mark.parametrize(
    "consultar",
    [
        lambda: analytics.get_monthly_historical_clickhouse(2025),
        lambda: analytics.get_24h_trends_clickhouse("pm25"),
        analytics.get_serie_por_sensor,
        analytics.get_hourly_pattern_clickhouse,
    ],
    ids=["mensual", "tendencia", "serie", "patron_horario"],
)
@pytest.mark.parametrize("con_clickhouse", [True, False], ids=["consulta_lenta", "ping_lento"])
def test_una_sola_consulta_en_vuelo_por_clave(consultar, con_clickhouse):
    llamadas = []

    def _lenta(*_a, **_k):
        llamadas.append(1)
        time.sleep(0.3)
        return [] if con_clickhouse else False

    ping = (lambda: True) if con_clickhouse else _lenta
    resultados = []
    with patch.object(analytics, "ping", ping), patch.object(analytics, "query_rows", _lenta):
        hilos = [threading.Thread(target=lambda: resultados.append(consultar())) for _ in range(8)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
    assert len(llamadas) == 1
    assert len(resultados) == 8 and all(r == resultados[0] for r in resultados)
