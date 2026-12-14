"""El límite por IP no alcanza solo: en IPv6 cada visitante tiene un /64 entero,
y la ruta saludable consume servicios de terceros que miran la IP del servidor.
"""
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.core import limiter as modulo
from app.core.limiter import limiter
from app.routers import routing

CUERPO = {"start": [3.4372, -76.5225], "end": [3.4568, -76.526], "transport_mode": "walk"}


def _clave(host: str) -> str:
    return modulo.limiter._key_func(SimpleNamespace(client=SimpleNamespace(host=host)))


def test_direcciones_del_mismo_64_comparten_contador():
    assert _clave("2001:db8:1:2::1") == _clave("2001:db8:1:2:ffff:ffff:ffff:ffff")
    assert _clave("2001:db8:1:2::1") != _clave("2001:db8:1:3::1")


@pytest.mark.parametrize("host", ["203.0.113.7", "testclient"])
def test_ipv4_y_nombres_quedan_igual(host):
    assert _clave(host) == host


def test_ipv4_mapeada_cuenta_como_la_ipv4():
    assert _clave("::ffff:203.0.113.7") == "203.0.113.7"


def test_la_ruta_saludable_tiene_tope_entre_todas_las_ip(client):
    from fastapi.testclient import TestClient

    async def _ruta(*_a, **_k):
        return {
            "path": [], "distance": 0, "durations": {}, "co2Saved": 0, "greenCoverage": 0,
            "averageICA": None, "healthScore": "B", "destinationName": "x",
        }

    limiter.reset()
    limiter.enabled = True
    try:
        with patch.object(routing, "calculate_healthy_route", _ruta):
            # Una IP que insiste: su exceso no puede gastar el cupo de las demás.
            una = TestClient(client.app, client=("198.51.100.200", 1))
            propias = [una.post("/api/routing/healthy-route", json=CUERPO).status_code for _ in range(100)]
            otras = []
            for n in range(20):
                c = TestClient(client.app, client=(f"198.51.100.{n}", 1))
                otras += [c.post("/api/routing/healthy-route", json=CUERPO).status_code for _ in range(5)]
    finally:
        limiter.enabled = False
        limiter.reset()
    assert propias.count(200) == 10
    assert otras.count(200) == 50, otras.count(200)
    assert set(otras) == {200, 429}
