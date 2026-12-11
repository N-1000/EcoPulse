# -*- coding: utf-8 -*-
# ===================================================
# El límite de 20/min de POST /api/chat/ tiene que ser por IP real del
# visitante y no evadible mandando un X-Forwarded-For inventado, con el
# arranque EXACTO del deploy de Oracle (deploy/oracle/Dockerfile, línea CMD).
#
# Se levanta un uvicorn real en un subproceso con esos argumentos (cambiando
# solo el puerto): el TestClient no sirve acá porque no pasa por el
# ProxyHeadersMiddleware de uvicorn, que es justo lo que se prueba. El
# conftest apaga el limiter para la sesión del TestClient, pero eso es otro
# proceso y no afecta a este.
#
# Topología del deploy: Caddy y uvicorn en la misma VM, uvicorn en
# 127.0.0.1 y con --forwarded-allow-ips 127.0.0.1. Las direcciones 127.0.0.2+
# simulan peers que NO son el proxy (Linux acepta todo 127.0.0.0/8 en lo).
#
# Cada test usa una clave de límite distinta (IP de origen o IP en el
# header), así que comparten un solo servidor sin pisarse los contadores.
# ===================================================
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

LIMITE = 20
RAIZ = Path(__file__).resolve().parents[2]
BACKEND = RAIZ / "backend"
DOCKERFILE = RAIZ / "deploy" / "oracle" / "Dockerfile"
CADDYFILE = RAIZ / "deploy" / "oracle" / "Caddyfile"

# Mensaje de más de 500 caracteres: chat.py lo rechaza antes de tocar MuadDib
# o ClickHouse, pero DESPUÉS del decorador del limiter, así que cuenta igual.
CUERPO = {"message": "x" * 501}

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="usa direcciones 127.0.0.2+ de loopback, que solo Linux enruta sin configurar")


def _cmd_del_dockerfile() -> list[str]:
    lineas = [l for l in DOCKERFILE.read_text(encoding="utf-8").splitlines() if l.startswith("CMD [")]
    assert len(lineas) == 1, "el Dockerfile de Oracle tiene que tener exactamente una línea CMD en forma JSON"
    return json.loads(lineas[0][len("CMD "):])


def _puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _con_puerto(cmd: list[str], puerto: int) -> list[str]:
    cmd = list(cmd)
    cmd[cmd.index("--port") + 1] = str(puerto)
    return cmd


def _esperar(url: str, proceso: subprocess.Popen, segundos: float = 180) -> None:
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        if proceso.poll() is not None:
            raise RuntimeError(f"el proceso terminó con código {proceso.returncode} antes de estar listo")
        try:
            if httpx.get(url, timeout=2).status_code < 500:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"{url} no respondió en {segundos} s")


def _terminar(proceso: subprocess.Popen) -> None:
    proceso.terminate()
    try:
        proceso.wait(timeout=15)
    except subprocess.TimeoutExpired:
        proceso.kill()


@pytest.fixture(scope="module")
def uvicorn_del_deploy():
    cmd = _cmd_del_dockerfile()
    assert cmd[0] == "uvicorn"
    puerto = _puerto_libre()
    entorno = dict(os.environ)
    entorno.pop("ANTHROPIC_API_KEY", None)
    entorno.setdefault("HF_HUB_OFFLINE", "1")
    # app.env entra al contenedor con --env-file: si alguien pusiera ahí
    # FORWARDED_ALLOW_IPS=*, uvicorn lo tomaría como default. El flag explícito
    # del CMD tiene que ganarle; por eso el test arranca con la variable en "*".
    entorno["FORWARDED_ALLOW_IPS"] = "*"
    proceso = subprocess.Popen(
        [sys.executable, "-m", *_con_puerto(cmd, puerto)],
        cwd=BACKEND,
        env=entorno,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        _esperar(f"http://127.0.0.1:{puerto}/openapi.json", proceso)
        yield puerto
    finally:
        _terminar(proceso)


def _cliente_desde(ip_origen: str) -> httpx.Client:
    return httpx.Client(transport=httpx.HTTPTransport(local_address=ip_origen), timeout=15)


def _estados(cliente: httpx.Client, url: str, xffs: list[str]) -> list[int]:
    return [cliente.post(url, json=CUERPO, headers={"X-Forwarded-For": xff}).status_code for xff in xffs]


def test_ip_falsa_desde_un_peer_que_no_es_el_proxy_no_evade_el_limite(uvicorn_del_deploy):
    # Alguien que llega a uvicorn sin pasar por Caddy (no debería poder: escucha
    # en 127.0.0.1) y cambia la IP del header en cada pedido.
    url = f"http://127.0.0.1:{uvicorn_del_deploy}/api/chat/"
    with _cliente_desde("127.0.0.2") as cliente:
        estados = _estados(cliente, url, [f"203.0.113.{i}" for i in range(1, LIMITE + 2)])
    assert estados[:LIMITE] == [200] * LIMITE
    assert estados[LIMITE] == 429


def test_detras_del_proxy_el_limite_es_por_ip_real_y_no_global(uvicorn_del_deploy):
    # El caso que rompía en HF: todos los visitantes con la IP del proxy.
    url = f"http://127.0.0.1:{uvicorn_del_deploy}/api/chat/"
    with _cliente_desde("127.0.0.1") as cliente:
        estados = _estados(cliente, url, ["198.51.100.1"] * (LIMITE + 1))
        otro_visitante = _estados(cliente, url, ["198.51.100.2"])
    assert estados[:LIMITE] == [200] * LIMITE
    assert estados[LIMITE] == 429
    assert otro_visitante == [200]


def test_xff_encadenado_cuenta_la_ip_que_agrego_el_proxy(uvicorn_del_deploy):
    # Si el proxy agregara su entrada al final en vez de reemplazar el header,
    # la parte que inventa el cliente queda a la izquierda y no tiene que contar.
    url = f"http://127.0.0.1:{uvicorn_del_deploy}/api/chat/"
    with _cliente_desde("127.0.0.1") as cliente:
        estados = _estados(cliente, url, [f"203.0.113.{i}, 198.51.100.3" for i in range(1, LIMITE + 2)])
    assert estados[:LIMITE] == [200] * LIMITE
    assert estados[LIMITE] == 429


@pytest.mark.skipif(shutil.which("caddy") is None, reason="caddy no está instalado; la VM lo verifica con deploy/oracle/verificar_limite.py")
def test_a_traves_de_caddy_el_xff_del_cliente_se_descarta(uvicorn_del_deploy):
    puerto_caddy = _puerto_libre()
    entorno = dict(os.environ, DOMINIO=f"http://127.0.0.1:{puerto_caddy}", UPSTREAM=f"127.0.0.1:{uvicorn_del_deploy}")
    caddy = subprocess.Popen(
        ["caddy", "run", "--config", str(CADDYFILE), "--adapter", "caddyfile"],
        env=entorno,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        _esperar(f"http://127.0.0.1:{puerto_caddy}/openapi.json", caddy, segundos=30)
        url = f"http://127.0.0.1:{puerto_caddy}/api/chat/"
        with _cliente_desde("127.0.0.4") as cliente:
            estados = _estados(cliente, url, [f"203.0.113.{i}" for i in range(1, LIMITE + 2)])
    finally:
        _terminar(caddy)
    assert estados[:LIMITE] == [200] * LIMITE
    assert estados[LIMITE] == 429
