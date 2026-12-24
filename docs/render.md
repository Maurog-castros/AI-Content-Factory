# Render local

`python -m content_factory.render proyecto.json --approve` convierte un proyecto en video sin proveedores ni costo.

| Opción | Uso |
| --- | --- |
| `--approve` | Aprueba el guion. Sin ella, solo se aceptan proyectos ya aprobados |
| `--output` | MP4 de salida. Por defecto, junto al JSON y con su mismo nombre. Si existe, se reemplaza |
| `--voice` | Nombre exacto de una voz de Windows. Por defecto, la primera en el idioma del proyecto |

La duración (30 o 60 s) y el formato vienen del proyecto: se eligen con `--duration` y `--format` al crearlo, o en el Studio.

## Etapas

1. **Voz.** [voice.py](../content_factory/voice.py) usa las voces de Windows y obtiene el segundo de cada palabra. Si una escena queda corta, se reparte la duración entre escenas sin cambiar el total. Si aún no cabe, la voz se acelera hasta 3 puntos. Si tampoco basta, falla y pide acortar.
2. **Imagen.** [scene.js](../content_factory/scene.js) dibuja 30 fotogramas por segundo en Chrome o Edge sin ventana. Los recibe un servidor temporal que solo escucha en este equipo.
3. **Montaje.** FFmpeg une imagen y voz en H.264 y AAC, con volumen normalizado a -15 LUFS.

Cada producción agrega al proyecto un trabajo `voice` y otro `edit`, con archivos, costo cero y error si lo hubo. Al terminar queda en `in_review`; si falla, en `failed`. En ambos casos se puede repetir con `--approve`.

## Plantillas

Tres plantillas se alternan por escena: torre, letreros y panel. Muestran hasta tres palabras clave cuando la voz las dice. No usan `visual_prompt`, reservado para Higgsfield.

Las palabras clave se eligen con reglas, sin modelos. **Marcar en negrita o código los conceptos importantes del documento** mejora el resultado: dos o más destacados en una escena reemplazan a las demás palabras.

## Límites

- La voz solo funciona en Windows.
- Si la voz ocupa menos del 60 % del video, se avisa: conviene agregar texto o elegir 30 s.
- Sin música ni efectos.
