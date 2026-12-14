"""
La portada no puede afirmar cifras ni coberturas sin fuente. El frontend no
tiene corredor de tests, así que se revisa el texto de los .tsx.
"""
import re
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src"

SIN_FUENTE = {
    "porcentaje de menor exposicion": r"\d+\s?%\s+menos",
    "comunas monitoreadas": r"\d+\s+Comunas",
    "malla integrada con la red publica": r"Malla de datos|red pública",
}


@pytest.mark.parametrize("patron", SIN_FUENTE.values(), ids=SIN_FUENTE.keys())
def test_portada_sin_afirmaciones_sin_fuente(patron):
    encontrados = [
        f"{archivo.relative_to(SRC).as_posix()}:{n}"
        for archivo in sorted(SRC.rglob("*.tsx"))
        for n, linea in enumerate(archivo.read_text(encoding="utf-8").splitlines(), 1)
        if re.search(patron, linea, re.IGNORECASE)
    ]
    assert encontrados == []
