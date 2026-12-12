# -*- coding: utf-8 -*-
# ===================================================
# ECOPULSE 2026 - core/en_vuelo.py
#
# Una sola ejecución en vuelo por clave: quien llega mientras otro hilo ya está
# calculando espera ese mismo resultado en vez de lanzar otra consulta. No es
# una caché; al terminar no guarda nada.
# ===================================================
import threading
from concurrent.futures import Future
from typing import Callable, Hashable, TypeVar

T = TypeVar("T")

_lock = threading.Lock()
_en_vuelo: dict[Hashable, Future] = {}


def una_en_vuelo(clave: Hashable, calcular: Callable[[], T]) -> T:
    with _lock:
        futuro = _en_vuelo.get(clave)
        es_el_primero = futuro is None
        if es_el_primero:
            futuro = _en_vuelo[clave] = Future()
    if not es_el_primero:
        return futuro.result()
    try:
        resultado = calcular()
    except BaseException as exc:
        futuro.set_exception(exc)
        raise
    else:
        futuro.set_result(resultado)
        return resultado
    finally:
        with _lock:
            del _en_vuelo[clave]
