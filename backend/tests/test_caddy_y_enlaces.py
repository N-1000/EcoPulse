"""Superficie del deploy y de la web: API de administración de Caddy y enlaces de noticias."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
ORACLE = RAIZ / "deploy" / "oracle"
ENLACE = RAIZ / "src" / "utils" / "enlaceSeguro.ts"
NOTICIAS = RAIZ / "src" / "components" / "dashboard" / "NoticiasSection.tsx"


def test_caddy_sin_api_de_administracion():
    lineas = [l.strip() for l in (ORACLE / "Caddyfile").read_text(encoding="utf-8").splitlines()]
    utiles = [l for l in lineas if l and not l.startswith("#")]
    # Las opciones globales van en el primer bloque, sin dirección.
    assert utiles[0] == "{" and "admin off" in utiles[1 : utiles.index("}")]


def test_nadie_recarga_caddy_por_la_api_de_administracion():
    # `caddy reload` (y `systemctl reload caddy`) usan esa API.
    for ruta in ORACLE.iterdir():
        if ruta.is_file() and ruta.name != "README.md":
            texto = "\n".join(
                l for l in ruta.read_text(encoding="utf-8").splitlines() if not l.lstrip().startswith("#")
            )
            assert not re.search(r"caddy reload|reload(-or-restart)? caddy", texto), ruta.name


def _node_ejecuta_ts() -> bool:
    if shutil.which("node") is None:
        return False
    salida = subprocess.run(["node", "-p", "process.features.typescript"], capture_output=True, text=True)
    return salida.stdout.strip() in ("strip", "transform")


@pytest.mark.skipif(not _node_ejecuta_ts(), reason="necesita un Node que ejecute .ts (22.18+)")
def test_solo_se_enlazan_urls_http():
    casos = [
        "https://example.org/n",
        "http://example.org/n",
        "HTTPS://example.org/n",
        "javascript:alert(1)",
        " JavaScript:alert(1)",
        "java\nscript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "vbscript:x",
        "//example.org/n",
        "/ruta",
        "#",
        "",
    ]
    programa = (
        f"import {{ enlaceSeguro }} from {json.dumps(ENLACE.as_uri())};"
        f"console.log(JSON.stringify({json.dumps(casos)}.map(u => enlaceSeguro(u) !== undefined)));"
    )
    salida = subprocess.run(
        ["node", "--input-type=module", "-e", programa], capture_output=True, text=True
    )
    assert salida.returncode == 0, salida.stderr
    assert json.loads(salida.stdout) == [True, True, True] + [False] * 9


def test_la_tarjeta_de_noticia_usa_el_enlace_filtrado():
    texto = NOTICIAS.read_text(encoding="utf-8")
    assert "href={enlaceSeguro(item.url)}" in texto
    assert "href={item.url}" not in texto
