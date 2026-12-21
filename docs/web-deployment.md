# Despliegue del Studio web (MVP)

Objetivo: `contentfactory.innovacionradical.cl`, en una raíz independiente de los sitios existentes.

## Versión 0.1

`web/index.html` es una aplicación HTML/CSS/JS autocontenida (sin servidor, CDN ni dependencias). Permite importar Markdown, preparar un storyboard determinista, editar escenas, guardar borradores localmente y exportar JSON. No consume créditos ni procesa videos.

## Despliegue cPanel

1. Verificar espacio, dominios y permisos de la cuenta.
2. Crear el subdominio aislado y confirmar la raíz documental (no compartir con el dominio principal).
3. Publicar únicamente `web/index.html` como `index.html` en esa raíz. No subir archivos .env, .git, código Python, credenciales ni otros proyectos.
4. Habilitar/verificar HTTPS y probar carga, persistencia, exportación y diseño móvil.
5. Para actualizar: conservar la versión anterior, sustituir el archivo, probar y registrar SHA/URL en Kanban. Ante fallo restaurar.

## Etapas posteriores

Diseñar una API autenticada para adaptar el contrato JSON, persistencia server-side, colas de trabajos, Higgsfield y voz. Revisar capacidad CloudLinux y presupuesto antes de habilitar renderizado. Mantener archivos audiovisuales fuera de cPanel y no publicar videos automáticamente.

No guardar API keys en el navegador. El MVP guarda los proyectos solo en el navegador, no ofrece sincronización ni autenticación y está destinado a contenido de prueba.
