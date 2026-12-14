"""Caddy no corta por defecto a quien manda la petición a cuentagotas."""
from pathlib import Path

CADDYFILE = Path(__file__).resolve().parents[2] / "deploy" / "oracle" / "Caddyfile"


def test_hay_plazos_para_cabeceras_cuerpo_e_inactividad():
    utiles = [
        l.strip() for l in CADDYFILE.read_text(encoding="utf-8").splitlines()
        if l.strip() and not l.strip().startswith("#")
    ]
    opciones_globales = utiles[1 : utiles.index("{$DOMINIO} {")]
    assert "timeouts {" in opciones_globales and "servers {" in opciones_globales
    for plazo in ("read_header", "read_body", "idle"):
        assert any(l.split()[0] == plazo for l in opciones_globales), plazo
