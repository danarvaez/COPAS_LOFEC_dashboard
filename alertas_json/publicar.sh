#!/usr/bin/env bash
# Genera alertas.json y lo publica en la rama «datos», VUELTAS veces, una cada hora.
# La rama tiene un solo commit, que se reemplaza en cada vuelta.
set -uo pipefail
cd "$(dirname "$0")/.."
VUELTAS=${VUELTAS:-1} CADA_S=${CADA_S:-3600} PUBLICAR=${PUBLICAR:-false}
salida=$(mktemp -d)/alertas.json
export GIT_AUTHOR_NAME=alertas-lofec GIT_AUTHOR_EMAIL=alertas-lofec@users.noreply.github.com
export GIT_COMMITTER_NAME=$GIT_AUTHOR_NAME GIT_COMMITTER_EMAIL=$GIT_AUTHOR_EMAIL

publicar() {
  local blob arbol commit
  blob=$(git hash-object -w "$salida") &&
  arbol=$(printf '100644 blob %s\talertas.json\n' "$blob" | git mktree) &&
  commit=$(git commit-tree "$arbol" -m "Alertas $(date -u +%FT%TZ)") &&
  git push --quiet --force origin "$commit:refs/heads/datos"
}

vuelta() {
  rm -f "$salida"
  timeout 900 node alertas_json/generar.js "$salida" || return 1
  if [ "$PUBLICAR" = true ]; then publicar; else cat "$salida"; fi
}

inicio=$(date +%s) fallo=0
for ((i = 0; i < VUELTAS; i++)); do
  espera=$((inicio + i * CADA_S - $(date +%s)))
  if [ "$espera" -gt 0 ]; then sleep "$espera"; fi
  # una vuelta con error no detiene las siguientes; el flujo queda en rojo solo si falla la última
  if vuelta; then fallo=0; else fallo=1; echo "::warning::No se pudo publicar en la vuelta $((i + 1))"; fi
done
exit "$fallo"
