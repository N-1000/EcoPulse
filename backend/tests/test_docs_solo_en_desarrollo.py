"""/docs, /redoc y /openapi.json son un mapa de la API: solo con ENABLE_DEV_ENDPOINTS=true.

`app` se arma al importar app.main, así que cada caso arranca un proceso limpio
(sin lifespan: no hace falta cargar el modelo para mirar las rutas).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

from app.core.config import Settings

BACKEND = Path(__file__).resolve().parents[1]
RUTAS = ["/docs", "/redoc", "/openapi.json"]

_PROGRAMA = """
import json
from fastapi.testclient import TestClient
from app.main import app
http = TestClient(app)
print(json.dumps([http.get(r).status_code for r in %r]))
""" % RUTAS


def _estados(valor: str) -> list[int]:
    # La variable de entorno le gana a un .env local.
    entorno = dict(os.environ, ENABLE_DEV_ENDPOINTS=valor)
    salida = subprocess.run(
        [sys.executable, "-c", _PROGRAMA], cwd=BACKEND, env=entorno, check=True, capture_output=True, text=True
    )
    return json.loads(salida.stdout.strip().splitlines()[-1])


def test_fuera_de_desarrollo_no_hay_documentacion():
    assert Settings.model_fields["enable_dev_endpoints"].default is False
    assert _estados("false") == [404, 404, 404]


def test_en_desarrollo_si():
    assert _estados("true") == [200, 200, 200]


def test_el_arranque_del_deploy_no_depende_de_la_documentacion():
    deploy = BACKEND.parent / "deploy" / "oracle"
    for nombre in ("arranque.sh", "ecopulse-demo.service", "Dockerfile", "verificar_limite.py"):
        texto = (deploy / nombre).read_text(encoding="utf-8")
        assert not any(ruta in texto for ruta in RUTAS), nombre
