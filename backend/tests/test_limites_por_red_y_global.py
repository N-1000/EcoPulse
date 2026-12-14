"""El límite por IP no alcanza solo: en IPv6 cada visitante tiene un /64 entero,
"""
from types import SimpleNamespace

import pytest

from app.core import limiter as modulo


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
