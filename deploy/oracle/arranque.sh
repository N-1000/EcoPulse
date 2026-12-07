#!/usr/bin/env bash
# Prepara la VM Ampere A1 (Ubuntu 24.04, aarch64) y levanta la demo.
# Idempotente: correrlo de nuevo reconstruye la imagen con el HEAD actual y
# reinicia el servicio.
#
#   sudo bash deploy/oracle/arranque.sh <dominio>
#
# Pide el token de GitHub (solo lectura sobre MuadDib) por teclado; no lo
# guarda en disco fuera de un archivo temporal en /dev/shm que se borra al salir.
set -euo pipefail

dominio="${1:?uso: sudo bash deploy/oracle/arranque.sh <dominio>}"
raiz="$(cd "$(dirname "$0")/../.." && pwd)"
# Se corre con sudo sobre un clon de otro usuario: sin safe.directory git se
# niega ("dubious ownership").
git_repo() { git -c safe.directory="$raiz" -C "$raiz" "$@"; }
dir_oracle="$raiz/deploy/oracle"
env_app=/etc/ecopulse-demo/app.env

fallar() { echo "ERROR: $*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || fallar "correr con sudo"
[ "$(uname -m)" = "aarch64" ] || fallar "esto es para la VM Ampere A1 (aarch64); acá es $(uname -m)"
. /etc/os-release
[ "${ID:-}" = "ubuntu" ] || fallar "probado solo en Ubuntu; acá es ${ID:-desconocido}"
case "$dominio" in
  http://*|https://*|*/*) fallar "el dominio va sin esquema ni ruta, p. ej. demo.ejemplo.com" ;;
esac

echo "== Paquetes: Docker y Caddy"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q docker.io docker-buildx curl gnupg iptables-persistent
if ! command -v caddy >/dev/null; then
  # Repositorio oficial de Caddy (el paquete de Ubuntu 24.04 es la 2.6, de 2022).
  curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/gpg.key \
    | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt \
    > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -q
  apt-get install -y -q caddy
fi
systemctl enable --now docker

echo "== Firewall del sistema: 80 y 443 (8000 queda cerrado)"
# Las imágenes Ubuntu de Oracle traen un REJECT al final de INPUT que deja
# pasar solo el 22. Las reglas se insertan antes de ese REJECT.
for puerto in 80 443; do
  if ! iptables -C INPUT -p tcp --dport "$puerto" -m state --state NEW -j ACCEPT 2>/dev/null; then
    linea_reject="$(iptables -L INPUT --line-numbers -n | awk '$2=="REJECT"{print $1; exit}')"
    if [ -n "$linea_reject" ]; then
      iptables -I INPUT "$linea_reject" -p tcp --dport "$puerto" -m state --state NEW -j ACCEPT
    else
      iptables -A INPUT -p tcp --dport "$puerto" -m state --state NEW -j ACCEPT
    fi
  fi
done
netfilter-persistent save

echo "== Variables del backend"
install -d -m 700 /etc/ecopulse-demo
if [ ! -f "$env_app" ]; then
  install -m 600 "$dir_oracle/app.env.example" "$env_app"
fi
if grep -Eq '^[[:space:]]*(export[[:space:]]+)?ANTHROPIC_API_KEY[[:space:]]*=' "$env_app"; then
  fallar "$env_app define ANTHROPIC_API_KEY; la demo corre sin Nivel 2. Borrá esa línea."
fi

echo "== Imagen (desde lo versionado en HEAD, nunca archivos sin commitear)"
tmp_token="$(mktemp -p /dev/shm)"
trap 'rm -f "$tmp_token"' EXIT
read -rsp "Token de GitHub con lectura sobre N-1000/MuadDib: " token; echo
[ -n "$token" ] || fallar "token vacío"
printf '%s' "$token" > "$tmp_token"
unset token
commit="$(git_repo rev-parse HEAD)"
git_repo archive --format=tar HEAD \
  | DOCKER_BUILDKIT=1 docker build \
      --secret id=GITHUB_TOKEN,src="$tmp_token" \
      --label "org.opencontainers.image.revision=$commit" \
      -f deploy/oracle/Dockerfile -t ecopulse-demo:actual -
rm -f "$tmp_token"

echo "== Servicio del backend"
install -m 644 "$dir_oracle/ecopulse-demo.service" /etc/systemd/system/ecopulse-demo.service
systemctl daemon-reload
systemctl enable ecopulse-demo
systemctl restart ecopulse-demo

echo "== Caddy"
install -m 644 "$dir_oracle/Caddyfile" /etc/caddy/Caddyfile
install -d /etc/systemd/system/caddy.service.d
printf '[Service]\nEnvironment=DOMINIO=%s\n' "$dominio" > /etc/systemd/system/caddy.service.d/ecopulse.conf
systemctl daemon-reload
DOMINIO="$dominio" caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
systemctl enable caddy
systemctl restart caddy

echo "== Esperando /health/ready (carga del modelo)"
listo=""
for _ in $(seq 1 90); do
  if respuesta="$(curl -fsS http://127.0.0.1:8000/health/ready 2>/dev/null)"; then
    listo="$respuesta"; break
  fi
  sleep 2
done
[ -n "$listo" ] || fallar "el backend no quedó listo en 180 s: journalctl -u ecopulse-demo -n 100"
echo "$listo"
echo "$listo" | grep -q '"nivel2_configurado":false' || fallar "Nivel 2 quedó configurado; no debería"

echo "== Exposición de puertos"
if ss -ltnH | awk '{print $4}' | grep -Eq '^(0\.0\.0\.0|\[::\]|\*):8000$'; then
  fallar "uvicorn escucha en todas las interfaces; tiene que ser solo 127.0.0.1"
fi
ss -ltnH | awk '{print $4}' | grep -E ':(80|443|8000)$' || true

echo
echo "Listo: commit $commit en https://$dominio"
echo "Desde OTRA máquina: python deploy/oracle/verificar_limite.py https://$dominio"
