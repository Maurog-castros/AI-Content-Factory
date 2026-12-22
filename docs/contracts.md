# Contrato de proyecto (v2)

La CLI y el Studio producen el mismo JSON. La estructura está en [project.schema.json](../content_factory/schemas/project.schema.json) y las reglas entre campos, en [contracts.py](../content_factory/contracts.py).

```powershell
python -m content_factory.validate archivo.json
```

## Partes

| Parte | Contenido |
| --- | --- |
| `brief` | Título, audiencia, idioma, duración (30 a 60 s), formato y material de origen |
| `script` | Guion con `version` y sus escenas |
| `script.scenes[]` | `id`, narración, prompt visual y duración |
| `jobs[]` | Trabajos de proveedores (`visual`, `voice`, `edit`): estado, intentos, costo, error y artefactos |
| `state` | Estado del proyecto |

## Reglas

- La duración de las escenas suma exactamente la del brief.
- Narración y prompt pueden quedar vacíos solo en `draft`.
- `requires_human_review` siempre es `true`.
- En modo `dry-run` el costo de los trabajos es cero.
- Un trabajo fallido lleva `error` y uno exitoso, al menos un artefacto.
- `script.version` aumenta cuando el guion cambia después de generar trabajos. Los trabajos anteriores conservan la versión con la que se hicieron.
- Los campos desconocidos se rechazan. No incluir claves ni tokens.

## Estados

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> approved
    approved --> draft
    approved --> producing
    producing --> in_review
    producing --> failed
    in_review --> draft
    in_review --> approved
    in_review --> done
    failed --> draft
    failed --> approved
    done --> [*]
```

`approved` significa que una persona aprobó el guion y `done`, que aprobó el video. El contrato valida la transición, no quién la hizo.

Trabajos: `pending` → `running` → `succeeded`, `failed` o `cancelled`. Un trabajo fallido puede volver a `pending`, y uno pendiente, cancelarse.

## Cambios de versión

Un cambio incompatible aumenta `schema_version`. El Studio convierte al abrir los borradores v1 guardados en el navegador y conserva la copia original. Los JSON v1 ya exportados no se convierten: hay que generarlos de nuevo.
