"""La imagen de deploy/oracle tiene que instalar las mismas versiones del stack
de embeddings que el venv con el que se compara la paridad x86/ARM. El pin vive
en deploy/oracle/constraints.txt y solo afecta a la imagen, no al CI."""

import re
from pathlib import Path

ORACLE = Path(__file__).resolve().parents[2] / "deploy" / "oracle"

# Versiones de backend/.venv. Si se actualizan allá, se actualizan acá.
VERSIONES = {
    "torch": "2.15.0",
    "sentence-transformers": "6.3.0",
    "transformers": "5.24.1",
    "tokenizers": "0.23.3",
    "huggingface_hub": "2.5.0",
    "numpy": "2.4.6",
    # La usa intent_router/typo_fallback.py en el Nivel 0.
    "rapidfuzz": "3.14.6",
}


def _instrucciones_pip() -> list[str]:
    texto = (ORACLE / "Dockerfile").read_text(encoding="utf-8")
    sin_comentarios = re.sub(r"(?m)^\s*#.*\n", "", texto)
    unido = sin_comentarios.replace("\\\n", " ")
    return [linea for linea in unido.splitlines() if "pip install" in linea]


def test_constraints_fija_las_versiones_del_venv():
    lineas = (ORACLE / "constraints.txt").read_text(encoding="utf-8").splitlines()
    pines = dict(
        linea.split("==") for linea in lineas if linea and not linea.startswith("#")
    )
    assert pines == VERSIONES


def test_todo_pip_install_de_la_imagen_usa_las_constraints():
    dockerfile = (ORACLE / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"(?m)^COPY .*deploy/oracle/constraints\.txt ", dockerfile)
    instrucciones = _instrucciones_pip()
    assert len(instrucciones) == 2
    for instruccion in instrucciones:
        assert "-c constraints.txt" in instruccion, instruccion
    assert f"torch=={VERSIONES['torch']}" in instrucciones[0]
