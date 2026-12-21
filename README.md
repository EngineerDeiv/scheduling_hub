# scheduling_hub

Sincroniza repositorios de notas con Git en una ejecución por lotes.

## Uso local

Con Git, Python 3.11 o posterior y un entorno virtual activo, ejecuta estos comandos desde el proyecto.

```sh
python -m pip install -e ".[dev]"
scheduling-hub status --repo all
scheduling-hub sync --repo wiki
```

Cada entrada de `registry.yml` relaciona el nombre usado por `--repo` con el directorio del clon. `workspace` se resuelve desde el directorio del registro y `path` desde el workspace. Si omites `path`, se usa el nombre del repositorio. Puedes seleccionar otro registro con `HUB_REGISTRY` y sobrescribir `workspace` con `HUB_WORKSPACE`.

`sync` trabaja sobre la rama fuente activa de cada repositorio. Crea commits fechados para las altas y los cambios y para las eliminaciones. Luego ejecuta `fetch` y decide entre publicar, avanzar por fast-forward, hacer rebase o guardar los commits locales en una rama `rescue/`. Las ramas `test`, `prod` y `rescue/*` se omiten en la sincronización local.

`status` usa las referencias de seguimiento disponibles en el clon. Cada comando emite una línea JSON por repositorio y devuelve `1` si alguno falla.

Para actualizar una rama local específica, indica su nombre con `--branch`. El Hub descarga la rama remota del mismo nombre y solo permite un avance directo. Así puedes actualizar `test` o `prod` mientras trabajas en otra rama.

```sh
scheduling-hub pull --repo wiki --branch test
scheduling-hub pull --repo wiki --branch prod
```

El `pull` sin `--branch` usa la referencia de seguimiento descargada de la rama de trabajo activa. Ejecuta `fetch` antes si quieres refrescar esa referencia.

## Promoción en GitHub Actions

En **Actions → Promover a test → Run workflow**, usa `all` para procesar los repositorios con un destino `github` en `registry.yml`. Para promover un solo repositorio, escribe su nombre completo `owner/repo`. Cada repositorio tiene su propio job y los demás siguen aunque alguno falle.

Una vez revisados los resultados de `test`, ejecuta **Promover a prod** con la misma selección. `prod` avanza desde `test` por fast-forward.

El secreto `PROMOTION_TOKEN` de `scheduling_hub` debe tener acceso de escritura a los repositorios seleccionados. Para publicar cambios en `.github/workflows`, el token también necesita **Workflows → Read and write**.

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

---

FLow:

![[Pasted image 20261221011556.png]]