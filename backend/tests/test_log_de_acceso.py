"""El log de acceso guarda la IP de cada visitante: que no guarde además a dónde quiere ir."""
import logging

import app.main  # noqa: F401  (instala el filtro)


def test_el_log_de_acceso_no_guarda_la_query_string():
    registro = logging.getLogger("uvicorn.access")
    record = registro.makeRecord(
        "uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
        ("203.0.113.7:5000", "GET", "/api/routing/best-destination?lat=3.4372&lng=-76.5225", "1.1", 200), None,
    )
    assert registro.filter(record)
    linea = record.getMessage()
    assert "/api/routing/best-destination HTTP/1.1" in linea
    assert "3.4372" not in linea and "?" not in linea
