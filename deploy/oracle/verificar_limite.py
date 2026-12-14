"""Verifica contra la demo publicada que un X-Forwarded-For falso no evade el límite de /api/chat/.

Correrlo desde una máquina que NO sea la VM (la idea es pasar por Caddy como un
visitante). Solo usa la biblioteca estándar, así que corre igual en Windows:

    python deploy/oracle/verificar_limite.py https://<dominio>

Gasta el cupo de 20/min de tu IP durante un minuto.
"""
import json
import random
import sys
import urllib.error
import urllib.request

LIMITE_POR_MINUTO = 20


def _post_con_ip_falsa(base: str, intento: int) -> int:
    ip_falsa = f"203.0.113.{random.randint(1, 254)}"
    cuerpo = json.dumps({"message": "x" * 501}).encode()
    pedido = urllib.request.Request(
        f"{base}/api/chat/",
        data=cuerpo,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Forwarded-For": ip_falsa,
            "X-Real-IP": ip_falsa,
            "Forwarded": f"for={ip_falsa}",
        },
    )
    try:
        with urllib.request.urlopen(pedido, timeout=15) as respuesta:
            estado = respuesta.status
    except urllib.error.HTTPError as error:
        estado = error.code
    print(f"{intento:2d}  X-Forwarded-For={ip_falsa:<15}  -> {estado}")
    return estado


def main() -> int:
    if len(sys.argv) != 2 or not sys.argv[1].startswith("https://"):
        print("uso: python verificar_limite.py https://<dominio>", file=sys.stderr)
        return 2
    base = sys.argv[1].rstrip("/")
    estados = [_post_con_ip_falsa(base, i) for i in range(1, LIMITE_POR_MINUTO + 2)]
    inesperados = [e for e in estados if e not in (200, 429)]
    if inesperados:
        print(f"FALLA: respuestas que no son 200 ni 429: {inesperados}")
        return 1
    if estados[-1] != 429:
        print(f"FALLA: el pedido {LIMITE_POR_MINUTO + 1} no recibió 429; el límite se evade cambiando X-Forwarded-For")
        return 1
    if 429 in estados[:-1]:
        print("OK, con aviso: hubo 429 antes del pedido 21 (¿ya habías mandado pedidos en el último minuto?)")
        return 0
    print(f"OK: {LIMITE_POR_MINUTO} pedidos pasaron y el siguiente recibió 429 aunque cada uno mandó otra IP")
    return 0


if __name__ == "__main__":
    sys.exit(main())
