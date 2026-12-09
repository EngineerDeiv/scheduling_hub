# AGENTS.md — scheduling_hub

## Qué es este repo
Automatiza la sincronización de mis repos de notas (Markdown/Obsidian) con GitHub.
Es procesamiento por eventos/lotes: se ejecuta, hace su trabajo y termina. No es un servicio continuo.

Repos de notas (hermanos de este repo en el workspace): my_wiki, math_notes, ean_notes, languages.
La lista vive en `registry.yaml`. Nunca escribas nombres de repos ni rutas fijas en el código.

## Fase actual: FASE 1 (solo Python + terminal)
Construir SOLO esto:
- Flujo 1 `sync` (en el PC): commit → fetch → status → push / pull / rebase / rescue.
- Flujos 2 y 3 `promote --to tst|prd` (los corre GitHub Actions).

NO crear todavía (es fase 2 o posterior): FastAPI, carpeta `api/`, Dockerfile, docker compose,
n8n, systemd, base de datos, llamadas a LLM. Si algo parece necesitarlos, pregunta primero.

## Estructura y reglas de capas
```
src/scheduling_hub/
├── config.py        lee registry.yaml (+ variables HUB_WORKSPACE, HUB_REGISTRY)
├── models.py        dataclasses: Repo, Registry, StepResult (solo datos, sin lógica)
├── core/            reglas PURAS: sin git, sin disco, sin red
│   ├── states.py    decide(ahead, behind) -> skip | push | pull | diverged
│   └── branches.py  ramas fuente = todas menos tst, prd y rescue/*
├── adapters/git.py  pasos git sueltos vía subprocess; ninguno llama a otro
├── steps.py         catálogo de pasos + candado; lo ÚNICO que llaman las puertas
├── pipelines/
│   ├── sync.py      flujo 1
│   └── promote.py   flujos 2 y 3
└── cli.py           puerta de terminal
```
- Las dependencias solo apuntan hacia adentro: `cli → steps/pipelines → adapters → core`.
- `core/` no importa nada del proyecto salvo otros módulos de `core/`.
- `cli.py` no tiene lógica: solo traduce argumentos a `steps`/`pipelines` e imprime.
- Un paso nuevo = una función en `adapters/git.py` + una entrada en `steps.STEPS`.

## Contrato del CLI
- `scheduling-hub <paso|sync|promote> --repo all|<nombre>`
- Imprime UNA línea JSON por repo: `{"repo","step","ok","busy","error","data"}`.
- Un repo que falla NO detiene a los demás. Código de salida 1 si alguno falló, si no 0.
- `steps.guarded()` nunca lanza excepciones: siempre devuelve un `StepResult`.

## Reglas de git (NO negociables)
- Nunca `push --force`, `reset --hard`, `clean -fd`, ni borrar ramas remotas.
- `pull` es solo fast-forward (`merge --ff-only @{upstream}`).
- Si el repo divergió: intentar `rebase`; si choca, `rebase --abort` y subir el trabajo local a
  `rescue/<rama>-<fecha>`. La rama original en GitHub no se toca.
- `tst` recibe las ramas fuente con `merge --no-ff`; un conflicto bloquea solo esa rama.
- `prd` solo avanza por fast-forward desde `tst`. Si no se puede, falla y reporta.
- Nadie escribe directo en `tst` ni en `prd` desde el PC.
- Todo paso debe poder repetirse sin daño (idempotente) y correr bajo `repo_lock`.

## Estilo de código
- Python ≥ 3.11, librería estándar primero. Dependencias permitidas: `pyyaml` (y `pytest` en dev).
- PROHIBIDO sin preguntar: GitPython, invoke, sh, plumbum, APScheduler, click/typer, pydantic.
  Git se llama con `subprocess.run([...])` en forma de lista, nunca `shell=True`.
- Debe funcionar en Windows y Linux: `pathlib.Path`, `encoding="utf-8"` al leer/escribir,
  nada de rutas con `/` o `\` escritas a mano.
- Type hints en todo, funciones cortas, comentarios y mensajes de error en español.
- Sin prints sueltos fuera de `cli.py`.

## Tests
- `pytest`, con repos temporales en `tmp_path` (`git init --bare` como "GitHub" + un clon).
- PROHIBIDO en tests: tocar `C:/workspace`, `~/workspace` o cualquier repo real, y usar la red.
- Configura identidad git en el test con `monkeypatch.setenv("GIT_AUTHOR_NAME", ...)`, etc.
- Cada regla de `core/` tiene su test; cada pipeline prueba: al día, push, pull,
  divergido sin choque (rebase) y divergido con choque (rescue).
- Una tarea está terminada solo cuando `pytest` pasa completo.

## Comandos
Windows (PowerShell):
```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
scheduling-hub status --repo all
```
Linux: igual, pero activando con `source .venv/bin/activate`.

## Privacidad
- Este repo es personal y puede ser público: nada de secretos, tokens ni contenido de trabajo.
- `.env` nunca se sube (está en `.gitignore`).
- No leas ni modifiques el contenido de las notas: este repo solo mueve commits y ramas.

## Cómo trabajar conmigo
- Avanza paso a paso: un archivo o una función por cambio, con su test.
- Antes de agregar una dependencia, carpeta o archivo nuevo que no esté arriba, pregunta.
- Explica brevemente qué cambiaste y por qué.