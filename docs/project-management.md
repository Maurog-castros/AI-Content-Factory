# Gestión de tareas

El tablero personal de Kanban es la fuente de verdad. Columnas propuestas: Backlog, Listo, En curso, Revisión, Bloqueado, Hecho.

## Rutina por sesión

1. Consultar permisos, tarjetas y revisiones actuales; leer comentarios e historial.
2. Tomar una tarea lista y registrar objetivo, acción y siguiente paso. Limitar WIP a una tarea activa por ejecutor.
3. Registrar evidencia de pruebas, commits y bloqueos con handoff; no marcar terminado hasta verificar.
4. Mover a Revisión cuando corresponda; a Hecho solo si se cumplen los criterios de aceptación.
5. No sobrescribir avances de terceros. Ante conflicto 409, volver a leer y reconciliar.
6. Consultar al propietario antes de decisiones que impliquen gastos, publicación, datos sensibles o cambios de alcance.

## Carga inicial

El script lee KANBAN_API_KEY y KANBAN_API_URL (base API de tableros) del entorno. No introducir secretos en archivos o tarjetas.

```powershell
python scripts/seed_kanban.py
python scripts/seed_kanban.py --apply
```

Por defecto solo muestra el plan tras consultar la API; con --apply crea el tablero si tiene permiso, listas ausentes y tarjetas sin duplicar por identificador ACF. Si hay más de un tablero homónimo, usar --board <slug>. Nunca reintenta escrituras inciertas automáticamente.
