# AI Content Factory

Plataforma experimental para convertir documentación técnica en contenido audiovisual educativo con IA. Enfoque inicial: DevOps, arquitectura cloud, software e inteligencia artificial.

## MVP

Entrada Markdown → brief y guion → storyboard → generación visual (Higgsfield) → voz y edición → revisión humana → exportación.

La versión inicial es un **dry run local**: crea un brief y escenas de demostración deterministas, sin llamar modelos ni proveedores externos.

## Inicio rápido

Requiere Python 3.11 o posterior, sin dependencias externas en esta fase. Las pruebas del Studio usan Node.js y se omiten si no está instalado.

```powershell
python -m content_factory examples/kubernetes.md --duration 30 --output artifacts/demo.json
python -m content_factory.validate artifacts/demo.json
python -m unittest discover -s tests -v
```

`--duration` acepta `30` o `60` segundos (60 por defecto) y `--format`, `9:16`, `16:9` o `1:1`.

## Generar el video

Requiere Windows con una voz en español, FFmpeg en el PATH y Chrome o Edge. No usa proveedores ni créditos.

1. Crea el JSON con la CLI o expórtalo desde el Studio.
2. Revisa y edita la narración de cada escena.
3. Genera el video. `--approve` confirma que una persona revisó el guion.

```powershell
python -m content_factory.render artifacts/demo.json --approve
```

Junto al JSON quedan el MP4, los subtítulos SRT y el audio WAV, y el proyecto pasa a revisión. Ver [cómo funciona](docs/render.md).

## Estructura

- `content_factory/`: flujo inicial, [contrato de proyecto](docs/contracts.md) y validador.
- `content_factory/render.py`: video a partir de un proyecto aprobado.
- `examples/`: documentación de entrada.
- `tests/`: pruebas unitarias.
- `docs/architecture.md`: diseño técnico y decisiones propuestas.
- `planning/backlog.json`: backlog de inicialización para importar al Kanban.
- `scripts/seed_kanban.py`: carga inicial al tablero con la API de agentes.
- `.github/workflows/ci.yml`: comprobaciones automáticas.

## Gestión del proyecto

El Kanban personal será la fuente de verdad para estados, bloqueos, responsables y entregas. El backlog versionado es una semilla inicial, no replica el estado actual del tablero. Ver [protocolo de trabajo](docs/project-management.md).

No se invoca Higgsfield, no se gasta crédito ni se publica contenido automáticamente hasta validar accesos y aprobar esas decisiones. Los secretos se obtienen del entorno, nunca del repositorio.

## Studio web (MVP)

Abre `public/index.html` en tu navegador: importación Markdown, configuración de video, storyboard editable, guardado local y exportación JSON. No requiere servicios externos. Ver [guía de despliegue](docs/web-deployment.md).
