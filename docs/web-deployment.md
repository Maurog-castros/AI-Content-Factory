# Despliegue del Studio web (MVP)

Objetivo: `ai-content-factory.innovacionradical.cl`, en una raíz independiente de los sitios existentes.

## Versión 0.1

`public/index.html` es una aplicación HTML/CSS/JS autocontenida (sin servidor, CDN ni dependencias). Permite importar Markdown, preparar un storyboard determinista, editar escenas, guardar borradores localmente y exportar JSON. No consume créditos ni procesa videos: el render se hace con la [CLI](render.md).

## Despliegue automático

Cada push a `main` ejecuta [Publicar sitio](../.github/workflows/mcp-deploy.yml), que sube el contenido de `public/` por FTPS a la raíz del subdominio. También se puede iniciar a mano desde Actions.

1. Mantener en `public/` únicamente contenido público. No agregar archivos .env, código Python ni credenciales.
2. Tras publicar, probar carga, persistencia, exportación y diseño móvil, y registrar SHA y URL en Kanban.
3. Para volver atrás, revertir el commit en `main`. El workflow no elimina archivos remotos: si se borra uno de `public/`, retirarlo también del servidor.

## Etapas posteriores

Diseñar una API autenticada para adaptar el contrato JSON, persistencia server-side, colas de trabajos, Higgsfield y voz. Revisar capacidad CloudLinux y presupuesto antes de habilitar renderizado. Mantener archivos audiovisuales fuera de cPanel y no publicar videos automáticamente.

No guardar API keys en el navegador. El MVP guarda los proyectos solo en el navegador, no ofrece sincronización ni autenticación y está destinado a contenido de prueba.
