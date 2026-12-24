# Kubernetes explicado como una ciudad

## Pods: los edificios
Un **pod** es la unidad más pequeña que puedes desplegar en Kubernetes. Dentro viven uno o más **contenedores**. Los contenedores de un mismo pod comparten red y almacenamiento, como vecinos que comparten entrada y bodega.

## Servicios: las direcciones
Los pods cambian, pero la **dirección** se mantiene. Un **servicio** ofrece una dirección estable para llegar a ellos. Quien visita la ciudad no necesita saber qué edificio lo atiende, porque el servicio reparte el **tráfico** entre los pods disponibles.

## Controladores: el mantenimiento
Los **controladores** comparan el estado real con el estado deseado. Si falta un pod, crean un **reemplazo**. Este ciclo se repite de forma continua, así que la ciudad vuelve a su plan sin que nadie intervenga.
