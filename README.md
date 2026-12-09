# scheduling_hub

Sincroniza repositorios de notas con Git en una ejecución por lotes.

## Uso local

Con Git, Python 3.11 o posterior y un entorno virtual activo, ejecuta estos comandos desde el proyecto.

```sh
python -m pip install -e ".[dev]"
scheduling-hub status --repo all
scheduling-hub sync --repo my_wiki
```

Cada entrada de `registry.yml` relaciona el nombre usado por `--repo` con el directorio del clon. `workspace` se resuelve desde el directorio del registro y `path` desde el workspace. Si omites `path`, se usa el nombre del repositorio. Puedes seleccionar otro registro con `HUB_REGISTRY` y sobrescribir `workspace` con `HUB_WORKSPACE`.

`sync` trabaja sobre la rama fuente activa de cada repositorio. Crea commits fechados para las altas y los cambios y para las eliminaciones. Luego ejecuta `fetch` y decide entre publicar, avanzar por fast-forward, hacer rebase o guardar los commits locales en una rama `rescue/`. Las ramas `tst`, `prd` y `rescue/*` se omiten en la sincronización local.

`status` usa las referencias de seguimiento disponibles en el clon. Cada comando emite una línea JSON por repositorio y devuelve `1` si alguno falla.

## Estructura

```shell
scheduling_hub/
├── pyproject.toml
├── registry.yml
├── src/scheduling_hub/
│   ├── cli.py
│   ├── config.py
│   ├── models.py
│   ├── core/
│   │   ├── states.py
│   │   └── branches.py
│   ├── adapters/git.py
│   ├── steps.py
│   └── pipelines/
│       ├── sync.py
│       └── promote.py
└── tests/
```