"""La credencial que abre MuadDib solo está presente mientras trabaja git.

Instalar dependencias ejecuta código de terceros (setup.py, backends de build):
con la llave o el token a mano, cualquiera de ellos podía llevárselos.
"""
import re
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[2]
CI = RAIZ / ".github" / "workflows" / "ci.yml"
DOCKERFILE = RAIZ / "deploy" / "oracle" / "Dockerfile"


def test_en_ci_no_se_instala_nada_con_la_llave_puesta():
    pasos = yaml.safe_load(CI.read_text(encoding="utf-8"))["jobs"]["backend"]["steps"]
    comandos = [str(p.get("run", "")) for p in pasos]
    pone = next(i for i, c in enumerate(comandos) if "muaddib_deploy" in c and "printf" in c)
    quita = next(i for i, c in enumerate(comandos) if 'rm -f "$HOME/.ssh/muaddib_deploy"' in c)
    con_llave = "\n".join(comandos[pone:quita])
    assert "fetch" in con_llave, "MuadDib se descarga mientras la llave está"
    assert not re.search(r"\bpip\b|\bnpm\b|\bpython", con_llave), con_llave
    assert pasos[quita].get("if") == "always()"


def _instrucciones_run() -> list[str]:
    texto = DOCKERFILE.read_text(encoding="utf-8")
    unido = re.sub(r"(?m)^\s*#.*\n", "", texto).replace("\\\n", " ")
    return [linea for linea in unido.splitlines() if linea.startswith("RUN ")]


def test_en_la_imagen_no_se_instala_nada_con_el_token_montado():
    con_token = [r for r in _instrucciones_run() if "id=GITHUB_TOKEN" in r]
    assert len(con_token) == 1
    assert "fetch" in con_token[0]
    assert not re.search(r"\bpip\b|\bpython", con_token[0]), con_token[0]


def test_la_imagen_final_no_hereda_la_etapa_del_token():
    etapas = re.split(r"(?m)^FROM ", DOCKERFILE.read_text(encoding="utf-8"))[1:]
    assert len(etapas) == 2
    assert "GITHUB_TOKEN" not in re.sub(r"(?m)^\s*#.*$", "", etapas[-1])


def test_el_log_publico_del_ci_no_muestra_codigo_de_muaddib():
    """Los logs de Actions de un repo público los lee cualquiera, y el traceback
    largo de pytest copia el código de cada función, también las de MuadDib."""
    pasos = yaml.safe_load(CI.read_text(encoding="utf-8"))["jobs"]["backend"]["steps"]
    comando = next(c for c in (str(p.get("run", "")) for p in pasos) if "-m pytest" in c)
    for opcion in ("--tb=line", "--show-capture=no", "--disable-warnings"):
        assert opcion in comando, comando
