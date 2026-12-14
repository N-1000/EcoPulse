"""La credencial que abre MuadDib solo está presente mientras trabaja git.

Instalar dependencias ejecuta código de terceros (setup.py, backends de build):
con la llave o el token a mano, cualquiera de ellos podía llevárselos.
"""
import re
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[2]
CI = RAIZ / ".github" / "workflows" / "ci.yml"


def test_en_ci_no_se_instala_nada_con_la_llave_puesta():
    pasos = yaml.safe_load(CI.read_text(encoding="utf-8"))["jobs"]["backend"]["steps"]
    comandos = [str(p.get("run", "")) for p in pasos]
    pone = next(i for i, c in enumerate(comandos) if "muaddib_deploy" in c and "printf" in c)
    quita = next(i for i, c in enumerate(comandos) if 'rm -f "$HOME/.ssh/muaddib_deploy"' in c)
    con_llave = "\n".join(comandos[pone:quita])
    assert "fetch" in con_llave, "MuadDib se descarga mientras la llave está"
    assert not re.search(r"\bpip\b|\bnpm\b|\bpython", con_llave), con_llave
    assert pasos[quita].get("if") == "always()"
