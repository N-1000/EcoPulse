"""ClickHouse configurado pero caído o colgado no puede agotar los hilos del servidor."""
from unittest.mock import patch

import pytest

from app.db import clickhouse


class _Cliente:
    def __init__(self):
        self.intentos = 0

    def query(self, *_a, **_k):
        self.intentos += 1
        raise OSError("sin respuesta")


@pytest.fixture(autouse=True)
def _sin_memoria():
    olvidar = getattr(clickhouse, "olvidar_ping_fallido", lambda: None)
    olvidar()
    yield
    olvidar()


def test_un_ping_fallido_no_se_reintenta_en_cada_pedido():
    cliente = _Cliente()
    with patch.object(clickhouse, "get_client", lambda: cliente):
        assert [clickhouse.ping() for _ in range(50)] == [False] * 50
    assert cliente.intentos == 1


def test_pasado_el_plazo_se_vuelve_a_probar():
    cliente, reloj = _Cliente(), [1000.0]
    with patch.object(clickhouse, "get_client", lambda: cliente), \
         patch.object(clickhouse.time, "monotonic", lambda: reloj[0]):
        clickhouse.ping()
        reloj[0] += clickhouse.SEGUNDOS_SIN_REPETIR_PING + 1
        clickhouse.ping()
    assert cliente.intentos == 2


def test_una_consulta_colgada_no_retiene_el_hilo_cinco_minutos():
    opciones = {}
    with patch.object(clickhouse.clickhouse_connect, "get_client", lambda **k: opciones.update(k)):
        clickhouse._build_client()
    assert opciones["send_receive_timeout"] <= 30
