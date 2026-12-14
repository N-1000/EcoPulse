"""Entradas raras: 422, nunca 500, y sin devolver lo que mandó el cliente.

El 422 por defecto de FastAPI incluye el valor recibido; con NaN o un
sustituto suelto (\\ud800) ese valor no se puede serializar y sale un 500.
"""
import pytest

MARCA = "valor-del-cliente-7351"
RUTA = "/api/routing/healthy-route"
RUTA_VALIDA = '"start": [3.45, -76.53], "end": [3.40, -76.54]'


@pytest.fixture
def http(client):
    # Un 500 tiene que verse como respuesta, no como excepción del TestClient.
    from fastapi.testclient import TestClient

    return TestClient(client.app, raise_server_exceptions=False)


def _post(http, ruta: str, cuerpo: str):
    return http.post(ruta, content=cuerpo.encode("ascii"), headers={"Content-Type": "application/json"})


@pytest.mark.parametrize(
    "ruta,cuerpo",
    [
        (RUTA, '{"start": [NaN, -76.53], "end": [3.40, -76.54], "transport_mode": "walk"}'),
        (RUTA, '{"start": [3.45, -76.53], "end": [3.40, Infinity], "transport_mode": "walk"}'),
        (RUTA, "{%s, \"transport_mode\": \"\\ud800\"}" % RUTA_VALIDA),
        (RUTA, "{%s, \"transport_mode\": \"%s\"}" % (RUTA_VALIDA, MARCA)),
        (RUTA, '{"start": [4.7110, -74.0721], "end": [3.40, -76.54], "transport_mode": "walk"}'),
        (RUTA, '{"start": "%s", "end": [3.40, -76.54], "transport_mode": "walk"}' % MARCA),
        (RUTA, '{"start": %s' % MARCA),
        ("/api/chat/", '{"message": NaN}'),
        ("/api/chat/", '{"message": "\\ud800"}'),
        ("/api/chat/", '{"message": "hola \\udfff %s"}' % MARCA),
        ("/api/chat/", '{"message": "hola", "current_page": "\\ud800"}'),
        ("/api/chat/", '{"message": "hola", "current_page": "%s"}' % (MARCA * 10)),
        ("/api/chat/", '{"message": ["%s"]}' % MARCA),
    ],
    ids=[
        "ruta_nan", "ruta_infinito", "modo_sustituto", "modo_desconocido", "fuera_de_cali",
        "start_texto", "json_roto", "mensaje_nan", "mensaje_sustituto", "mensaje_sustituto_con_texto",
        "pagina_sustituto", "pagina_larga", "mensaje_lista",
    ],
)
def test_422_sin_eco(http, ruta, cuerpo):
    respuesta = _post(http, ruta, cuerpo)
    assert respuesta.status_code == 422, respuesta.text[:200]
    for recibido in (MARCA, "4.711", "-74.07", "NaN", "Infinity", "nan", "inf,", "ud800"):
        assert recibido not in respuesta.text
    errores = respuesta.json()["detail"]
    assert errores and all(set(e) == {"type", "loc", "msg"} for e in errores)


@pytest.mark.parametrize("consulta", ["lat=nan&lng=-76.53", "lat=4.711&lng=-74.0721", "lat=%s&lng=-76.53" % MARCA])
def test_mejor_destino_rechaza_sin_eco(http, consulta):
    respuesta = http.get(f"/api/routing/best-destination?{consulta}")
    assert respuesta.status_code == 422
    for recibido in (MARCA, "4.711", "-74.07", "nan"):
        assert recibido not in respuesta.text


@pytest.mark.parametrize("modo", ["walk", "bike", "skates", "skateboard", "escooter"])
def test_los_modos_de_la_web_siguen_sirviendo(modo):
    from app.models.route import RouteRequest

    assert RouteRequest(start=[3.45, -76.53], end=[3.40, -76.54], transport_mode=modo).transport_mode == modo


@pytest.mark.parametrize("pagina", ["inicio", "mapa", "calidad-aire", "tendencias", "predicciones", "noticias", "sobre"])
def test_las_paginas_de_la_web_siguen_sirviendo(http, pagina):
    assert http.post("/api/chat/", json={"message": "hola 🌳 año", "current_page": pagina}).status_code == 200
