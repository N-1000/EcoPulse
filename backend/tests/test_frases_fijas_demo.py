# -*- coding: utf-8 -*-
# ===================================================
# Frases que la demo pública manda tal cual y que tienen que resolverse sin
# depender del modelo de embeddings: las preguntas sugeridas del chat
# (EcopulseChat.tsx) y los saludos más comunes.
#
# Se prueban contra Nivel 0 solo (resolve con canonical_data=None): el
# resultado no depende de los scores de Nivel 1, que cambian con el modelo
# y con la CPU (la paridad medida en x86 no vale para ARM). Si una de estas
# frases se resolviera solo en Nivel 1, este test lo marcaría igual.
#
# Origen: docs/pendientes-config-ecopulse.md de MuadDib ("buenos dias"
# resolvía consultar_plan_borondo; "calidad del aire mañana" escalaba) y
# las 2 de 4 preguntas sugeridas que escalaban en la demo.
# ===================================================
import re
from pathlib import Path

import pytest

from intent_router.config_loader import cargar_config
from intent_router.router import resolve

from app.muaddib_client.loader import CANONICAL_PATH, CONFIG_PATH, ENTITIES_PATH, RULES_PATH
from app.muaddib_client.tools import HERRAMIENTAS

_CHAT_TSX = Path(__file__).resolve().parents[2] / "src" / "components" / "chat" / "EcopulseChat.tsx"

# Intención esperada para cada pregunta sugerida del frontend. Si se cambia
# o se agrega una pregunta en EcopulseChat.tsx, el test de abajo que compara
# las dos listas falla hasta que se declare acá qué debe resolver.
_PREGUNTAS_SUGERIDAS: dict[str, str] = {
    "¿Cuál es el nodo con mayor contaminación ahora mismo?": "consultar_nodo_mas_contaminado",
    "¿Cuál será la calidad del aire mañana?": "consultar_pronostico",
    "¿Qué ruta es más saludable para salir a correr?": "consultar_ruta_saludable",
    "¿Qué zonas verdes hay en Cali?": "consultar_parques_zonas_verdes",
}

_SALUDOS = ["buenas", "Buenas!", "buenos días", "buenas noches", "buen día"]


@pytest.fixture(scope="module")
def config():
    return cargar_config(CONFIG_PATH, RULES_PATH, ENTITIES_PATH, CANONICAL_PATH, HERRAMIENTAS)


def _preguntas_del_frontend() -> list[str]:
    fuente = _CHAT_TSX.read_text(encoding="utf-8")
    bloque = re.search(r"SUGGESTED_QUESTIONS[^=]*=\s*\[(.*?)\];", fuente, re.S)
    assert bloque is not None, f"no se encontró SUGGESTED_QUESTIONS en {_CHAT_TSX}"
    return re.findall(r"text:\s*'([^']*)'", bloque.group(1))


def test_las_preguntas_del_frontend_son_las_declaradas_aca():
    assert _preguntas_del_frontend() == list(_PREGUNTAS_SUGERIDAS)


def _unica_decision(mensaje, config):
    decisiones = resolve(mensaje, config, None).decisiones
    assert len(decisiones) == 1, f"{mensaje!r}: {len(decisiones)} cláusulas"
    return decisiones[0]


@pytest.mark.parametrize("pregunta", list(_PREGUNTAS_SUGERIDAS))
def test_pregunta_sugerida_resuelve_en_nivel0(config, pregunta):
    decision = _unica_decision(pregunta, config)
    assert (decision.nivel, decision.intencion) == (0, _PREGUNTAS_SUGERIDAS[pregunta]), decision.motivos_escalada


# EcoPulse no tiene datos por comuna: una pregunta por comunas no se fuerza
# en Nivel 0 a un ranking de nodos, que respondería otra cosa.
def test_pregunta_por_comunas_no_se_fuerza_en_nivel0(config):
    decision = _unica_decision("¿Qué comunas tienen el aire más limpio en Cali?", config)
    assert decision.intencion != "consultar_ranking_nodos_ica"


@pytest.mark.parametrize("saludo", _SALUDOS)
def test_saludo_resuelve_en_nivel0(config, saludo):
    decision = _unica_decision(saludo, config)
    assert (decision.nivel, decision.intencion) == (0, "saludo_cortesia"), decision.motivos_escalada


# Nivel 1 no sabe decir "esto no es un pedido": un ejemplo de navegación sin
# el destino atrae texto vago y termina moviendo a la persona de página sin
# que lo pida.
def test_cada_ejemplo_de_navegar_mapa_nombra_el_mapa(config):
    [declarada] = [i for i in config["canonical_intents"] if i["name"] == "navegar_mapa"]
    sin_destino = [f for f in declarada["phrases"] if not re.search(r"\bmapa\b", f)]
    assert sin_destino == []


# navegar_inicio queda solo en Nivel 0: en Nivel 1 no separaba "vuelve al
# inicio" de "empecemos de nuevo" (ver canonical.yaml).
def test_navegar_inicio_no_esta_en_nivel1(config):
    assert "navegar_inicio" not in [i["name"] for i in config["canonical_intents"]]


@pytest.mark.parametrize("mensaje", ["inicio", "home", "principal"])
def test_navegar_inicio_resuelve_en_nivel0(config, mensaje):
    decision = _unica_decision(mensaje, config)
    assert (decision.nivel, decision.intencion) == (0, "navegar_inicio"), decision.motivos_escalada


def test_frase_de_nivel0_con_enie_coincide_con_lo_que_escribe_la_persona(config):
    # normalize() protege la ñ: una frase escrita "manana" en el YAML nunca
    # coincide con "mañana". Esto pasaba con "calidad del aire manana".
    decision = _unica_decision("calidad del aire mañana", config)
    assert (decision.nivel, decision.intencion) == (0, "consultar_pronostico"), decision.motivos_escalada


# Sin ñ es como se escribe a menudo desde el celular. normalize() distingue
# "manana" de "mañana", así que cada frase necesita las dos grafías.
@pytest.mark.parametrize(
    "mensaje",
    [
        "calidad del aire mañana",
        "calidad del aire manana",
        "¿Cuál será la calidad del aire mañana?",
        "cual sera la calidad del aire manana",
    ],
)
def test_pronostico_resuelve_en_nivel0_con_y_sin_enie(config, mensaje):
    decision = _unica_decision(mensaje, config)
    assert (decision.nivel, decision.intencion) == (0, "consultar_pronostico"), decision.motivos_escalada
