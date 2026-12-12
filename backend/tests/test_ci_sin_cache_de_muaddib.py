"""El repo de EcoPulse es público y sus cachés de Actions las puede leer un PR de un fork.

MuadDib es privado: ningún job que lo instale puede guardar en caché nada que
contenga su wheel (la caché de pip de setup-python, o un actions/cache sobre
pip o el venv).
"""
from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"

# Rutas que un job con MuadDib puede guardar con actions/cache: solo el modelo,
# que es público. Cualquier otra se revisa a mano antes de sumarla acá.
RUTAS_PERMITIDAS = {"~/.cache/huggingface"}


def _instala_muaddib(job: dict) -> bool:
    comandos = "\n".join(str(paso.get("run", "")) for paso in job.get("steps", []))
    # `-r backend/requirements.txt` trae la línea git+ de MuadDib; el job de
    # auditoría que la filtra usa otro archivo (requirements-sin-muaddib.txt).
    return "-r backend/requirements.txt" in comandos or "N-1000/MuadDib.git" in comandos


def _jobs_con_muaddib():
    for ruta in sorted(WORKFLOWS.glob("*.y*ml")):
        for nombre, job in yaml.safe_load(ruta.read_text(encoding="utf-8"))["jobs"].items():
            if _instala_muaddib(job):
                yield f"{ruta.name}:{nombre}", job


def test_hay_al_menos_un_job_vigilado():
    assert [n for n, _ in _jobs_con_muaddib()] == ["ci.yml:backend"]


def test_ningun_job_con_muaddib_cachea_paquetes():
    problemas = []
    for nombre, job in _jobs_con_muaddib():
        for paso in job["steps"]:
            accion = str(paso.get("uses", "")).split("@")[0]
            opciones = paso.get("with", {})
            if accion.startswith("actions/setup-"):
                problemas += [f"{nombre}: {accion} con `{k}`" for k in ("cache", "cache-dependency-path") if k in opciones]
            elif accion.split("/")[:2] == ["actions", "cache"]:
                rutas = {r.strip() for r in str(opciones.get("path", "")).splitlines() if r.strip()}
                problemas += [f"{nombre}: actions/cache guarda {r}" for r in sorted(rutas - RUTAS_PERMITIDAS)]
    assert problemas == []
