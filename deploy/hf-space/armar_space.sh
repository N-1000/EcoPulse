#!/usr/bin/env bash
# Arma el contenido del Space en $1 desde lo VERSIONADO en HEAD (git archive):
# nunca copia .env, corpus privados ni archivos sin commitear.
#   bash deploy/hf-space/armar_space.sh <carpeta-del-clon-del-space>
set -euo pipefail
destino="${1:?uso: armar_space.sh <carpeta-destino>}"
raiz="$(git rev-parse --show-toplevel)"
cd "$raiz"
rm -rf "$destino/backend"
mkdir -p "$destino"
git archive HEAD backend/app backend/requirements.txt | tar -x -C "$destino"
cp deploy/hf-space/Dockerfile deploy/hf-space/README.md "$destino/"
echo "Space armado en $destino desde $(git rev-parse --short HEAD)"
