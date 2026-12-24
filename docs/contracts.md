# Contrato de proyecto (v3)

La CLI y el Studio producen el mismo JSON. La estructura está en [project.schema.json](../content_factory/schemas/project.schema.json) y las reglas entre campos, en [contracts.py](../content_factory/contracts.py).

```powershell
python -m content_factory.validate archivo.json
```

## Partes

| Parte | Contenido |
| --- | --- |
| `brief` | Título, audiencia, idioma, duración (30 o 60 s), formato, material de origen y enlaces citados (`references`) |
| `script` | Guion con `version` y sus escenas |
| `script.scenes[]` | `id`, narración, prompt visual, duración y líneas del material de origen (`source_lines`, nulo si se desconocen) |
| `jobs[]` | Trabajos de proveedores (`visual`, `voice`, `edit`): estado, intentos, costo, error y artefactos |
| `state` | Estado del proyecto |

## Ingesta

[ingest.py](../content_factory/ingest.py) convierte el Markdown en secciones y el Studio repite la misma lógica.

- Cada encabezado `#` o `##` posterior al título es una sección. El texto previo al primero también cuenta. Sin subtítulos, cada párrafo es una sección. Se usan las primeras 6 y se avisa si quedan más.
- El código, las tablas, las imágenes, los comentarios y los metadatos YAML no se narran. Los encabezados subrayados con `===` o `---` no se reconocen.
- La narración inicial son frases textuales del documento que caben en la escena, a 2,1 palabras por segundo.
- Máximo 30.000 caracteres. El texto que lo supera se rechaza, no se recorta.
- Se rechazan claves, tokens, contraseñas, correos y RUT, indicando tipo y línea, nunca el valor. Los correos de ejemplo, como los de `example.com`, también se rechazan; los remotos `git@servidor`, no. Solo se revisa el documento, no el título, la audiencia ni las escenas editadas a mano. La detección usa patrones y puede fallar: no reemplaza la revisión humana.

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

Un cambio incompatible aumenta `schema_version`. El Studio convierte al abrir los borradores v1 y v2 guardados en el navegador y conserva la copia original. Las duraciones distintas de 30 o 60 s se ajustan a la más cercana. Los JSON de versiones anteriores ya exportados no se convierten: hay que generarlos de nuevo.
