# -*- coding: utf-8 -*-
"""Compara cómo resuelve el chat la config de una revisión base contra la del árbol de trabajo, con el modelo real.

Uso (desde backend/, en el venv del backend):
    python scripts/medir_config_demo.py RUTA_A_MUADDIB [REV_BASE]

RUTA_A_MUADDIB es un clon de N-1000/MuadDib: de ahí salen las 216 frases de
experimentos/observacion_conversaciones_2026-11-16/conversaciones*.json, cada
una con la intención que una persona que conoce el producto esperaría
("espera"). REV_BASE es la revisión de EcoPulse contra la que se compara
(por defecto origin/dev); sus cuatro YAML se leen con `git show`.

Criterio fijado ANTES de medir (2026-12-07). Sale con 1 si no se cumple:
  1. Cada caso de CASOS_OBJETIVO resuelve en Nivel 0 o 1 con su intención.
  2. Ningún turno de las conversaciones que en la base coincidía con
     "espera" deja de coincidir en el árbol de trabajo.
Los turnos que cambian de una respuesta equivocada a otra se listan, pero
no hacen fallar la corrida.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from intent_router.config_loader import cargar_config  # noqa: E402
from intent_router.embeddings import MODEL_DEFAULT, load_model, precompute_canonical  # noqa: E402
from intent_router.router import resolve  # noqa: E402

from app.muaddib_client.tools import HERRAMIENTAS  # noqa: E402

CLIENTE = BACKEND / "app" / "muaddib_client"
YAMLS = ("config.yaml", "rules_nivel0.yaml", "entities.yaml", "canonical.yaml")
CONVERSACIONES = (
    "conversaciones.json",
    "conversaciones_ronda2.json",
    "conversaciones_ronda3.json",
)

# Frases que no están en canonical.yaml (fuera de muestra). Las tres primeras
# son los ejemplos de docs/pendientes-config-ecopulse.md de MuadDib.
CASOS_OBJETIVO: dict[str, str] = {
    "kiero ver el mapa": "navegar_mapa",
    "vuelve al inicio": "navegar_inicio",
    "que ruta me recomiendas para correr": "consultar_ruta_saludable",
    "quiero ver el mapa": "navegar_mapa",
    "abrime el mapa": "navegar_mapa",
    "volver a la pagina de inicio": "navegar_inicio",
    "dame una ruta con aire limpio": "consultar_ruta_saludable",
}


def _cargar(directorio: Path, modelo):
    rutas = [directorio / n for n in YAMLS]
    config = cargar_config(*rutas, HERRAMIENTAS)
    return config, precompute_canonical(config, modelo)


def _base_en_tmp(rev: str, destino: Path) -> Path:
    for nombre in YAMLS:
        ruta = f"backend/app/muaddib_client/{nombre}"
        contenido = subprocess.run(
            ["git", "show", f"{rev}:{ruta}"], cwd=BACKEND, check=True, capture_output=True
        ).stdout
        (destino / nombre).write_bytes(contenido)
    return destino


def _resumen(mensaje: str, config, canonical) -> tuple[str, str]:
    decisiones = resolve(mensaje, config, canonical).decisiones
    if any(d.nivel == 2 for d in decisiones):
        detalle = " + ".join(f"{d.candidato_descartado or '-'}:{','.join(d.motivos_escalada)}" for d in decisiones)
        return "escalar", f"N2 [{detalle}]"
    intenciones = " + ".join(str(d.intencion) for d in decisiones)
    niveles = ",".join(str(d.nivel) for d in decisiones)
    return intenciones, f"N{niveles} {intenciones}"


def _turnos(muaddib: Path) -> list[tuple[str, str]]:
    carpeta = muaddib / "experimentos" / "observacion_conversaciones_2026-11-16"
    turnos: list[tuple[str, str]] = []
    for nombre in CONVERSACIONES:
        datos = json.loads((carpeta / nombre).read_text(encoding="utf-8"))
        for conversacion in datos["conversaciones"]:
            turnos.extend((t["texto"], t["espera"]) for t in conversacion["turnos"])
    return turnos


def main() -> int:
    muaddib = Path(sys.argv[1])
    rev = sys.argv[2] if len(sys.argv) > 2 else "origin/dev"
    modelo = load_model(MODEL_DEFAULT)
    if modelo is None:
        print("no cargó el modelo de embeddings")
        return 2

    with tempfile.TemporaryDirectory() as tmp:
        base = _cargar(_base_en_tmp(rev, Path(tmp)), modelo)
    nueva = _cargar(CLIENTE, modelo)

    fallas = 0
    print(f"== Casos objetivo (base {rev} -> árbol de trabajo)")
    for mensaje, esperada in CASOS_OBJETIVO.items():
        _, antes = _resumen(mensaje, *base)
        obtenida, despues = _resumen(mensaje, *nueva)
        ok = obtenida == esperada
        fallas += not ok
        print(f"  [{'ok' if ok else 'FALLA'}] {mensaje!r} espera={esperada}: {antes} -> {despues}")

    turnos = _turnos(muaddib)
    regresiones = mejoras = otros = 0
    print(f"== Turnos que cambian ({len(turnos)} en total)")
    for mensaje, espera in turnos:
        a, antes = _resumen(mensaje, *base)
        b, despues = _resumen(mensaje, *nueva)
        if antes == despues:
            continue
        if a == espera and b != espera:
            regresiones += 1
            marca = "REGRESION"
        elif a != espera and b == espera:
            mejoras += 1
            marca = "mejora"
        else:
            otros += 1
            marca = "cambia"
        print(f"  [{marca}] {mensaje!r} espera={espera}: {antes} -> {despues}")

    aciertos_base = sum(_resumen(m, *base)[0] == e for m, e in turnos)
    aciertos_nueva = sum(_resumen(m, *nueva)[0] == e for m, e in turnos)
    print(f"== Coinciden con 'espera': base {aciertos_base}/{len(turnos)}, árbol {aciertos_nueva}/{len(turnos)}")
    print(f"== Mejoras {mejoras}, regresiones {regresiones}, otros cambios {otros}; casos objetivo fallidos {fallas}")
    return 1 if fallas or regresiones else 0


if __name__ == "__main__":
    sys.exit(main())
