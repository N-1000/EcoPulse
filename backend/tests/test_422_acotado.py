"""Un 422 no puede pesar más que el pedido que lo causó.

La validación corre antes del límite por IP: 60 KB con 20.000 elementos inválidos
devolvían 2,5 MB de errores.
"""
import json


def test_miles_de_errores_dan_una_respuesta_corta(client):
    cuerpo = json.dumps(
        {"start": [""] * 20000, "end": [3.4, -76.5], "transport_mode": "walk"}, separators=(",", ":")
    )
    respuesta = client.post(
        "/api/routing/healthy-route", content=cuerpo, headers={"content-type": "application/json"}
    )
    assert respuesta.status_code == 422
    assert len(respuesta.content) < 4000, len(respuesta.content)
