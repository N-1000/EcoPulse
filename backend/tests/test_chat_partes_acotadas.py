"""Cada parte de un mensaje es una inferencia de Nivel 1: su número lo acota el servidor.

500 caracteres de "ver mapa y ver mapa y..." eran 46 inferencias (segundos de CPU
por pedido); en una VM de 1 OCPU una sola IP la saturaba sin pasar el límite.
"""
from unittest.mock import patch

import pytest

from app.routers import chat


@pytest.mark.parametrize("mensaje", [("ver mapa y " * 50)[:499], ("di o " * 100)[:499]], ids=["verbos", "o"])
def test_un_mensaje_con_demasiadas_partes_no_llega_al_router(client, mensaje):
    async def _no_llamar(*_a, **_k):
        raise AssertionError("el router no debía correr")

    with patch.object(chat, "resolve_async", _no_llamar):
        respuesta = client.post("/api/chat/", json={"message": mensaje})
    assert respuesta.status_code == 200
    assert respuesta.json()["reply"] == chat.MENSAJE_DEMASIADAS_PARTES


def test_un_mensaje_con_varias_preguntas_sigue_resolviendo(client):
    respuesta = client.post("/api/chat/", json={"message": "quiero ver el mapa y quiero ver las noticias"})
    assert respuesta.json()["reply"] != chat.MENSAJE_DEMASIADAS_PARTES
    assert respuesta.json()["ai_actions"]
