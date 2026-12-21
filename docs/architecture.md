# Arquitectura propuesta

## Flujo

```mermaid
flowchart LR
    A[Markdown o README] --> B[Brief e investigación]
    B --> C[Guion]
    C --> D[Storyboard]
    D --> E[Adaptador Higgsfield]
    C --> F[Adaptador de voz]
    E --> G[FFmpeg]
    F --> G
    G --> H[Revisión humana]
    H --> I[Exportación]
```

## Decisiones iniciales (revisables)

- Python y contratos JSON para desacoplar etapas. CLI primero; FastAPI y cola de trabajos después.
- Orquestación determinista primero; evaluar LangGraph cuando exista necesidad demostrable de estados, ramas y reanudación.
- Proveedores visuales y voz detrás de interfaces. Validar MCP/CLI oficiales de Higgsfield, autenticación, cuotas, capacidades y términos antes de implementar.
- Archivos locales en MVP; PostgreSQL y almacenamiento de objetos solo cuando sean necesarios.
- No enviar documentación confidencial a proveedores; filtrar datos sensibles y verificar licencias de material, voz e imágenes.
- Trazabilidad: job ID, versión de guion, proveedor, duración, estado, errores, costo y artefactos. No registrar secretos.
- La publicación se mantiene manual hasta una autorización explícita.
- Reintentos acotados, idempotencia y presupuesto por trabajo en etapas con costo.

## Criterio MVP

Un README público pasa por cada etapa, genera un clip de 30–60 s con subtítulos y revisión humana, y puede reproducirse con evidencia y costos controlados.
