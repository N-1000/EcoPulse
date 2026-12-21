# AGENTS.md — flujo de ramas

- `main`, `qa` y `dev` son permanentes. Nadie hace push directo a ellas ni usa `--force`.
- Cada cambio va en su rama `fix/...` o `feat/...` creada desde `dev`: un cambio por rama, con un test que falle antes.
- Cada salto es un PR con la CI en verde y merge commit, sin squash: `fix/...` -> `dev` -> `qa` -> `main`.
- En `qa`: suite completa, pruebas de punta a punta, revisión del agente de QA y pruebas manuales del dueño.
- El agente de QA deja en el PR qué probó, sobre qué commit y el resultado.
- Un bug hallado en `qa` se arregla en una rama nueva desde `dev`, nunca en `qa`.
- Urgencia en `main`: `fix/...` desde `main`, PR a `main` y luego a `qa` y a `dev`.
- Solo el dueño aprueba los PR. Al unir, se borra la rama `fix/...` o `feat/...`.
- El agente no hace push ni merge sin permiso explícito.
- CI (`.github/workflows/ci.yml`): corre en push y pull_request de `main`, `qa` y `dev`.
- Tests del backend: `cd backend && .venv/Scripts/python.exe -m pytest -q`. Frontend: `npx tsc --noEmit` y `npm run build`.
- No uses `git add -A`: el repo tiene archivos locales sin versionar (por ejemplo `HANDOFF.md`).
