"""Voz local y gratuita con las voces instaladas en Windows."""
import json
import re
import subprocess
import sys
import tempfile
import wave
from array import array
from pathlib import Path

NAME = "windows-speech"
SAMPLE_RATE = 16000


class VoiceError(RuntimeError):
    pass


def _speech_end(path: Path) -> float:
    """Segundo en que termina la voz, sin el silencio final."""
    with wave.open(str(path)) as audio:
        samples = array("h", audio.readframes(audio.getnframes()))
    last = next((i for i in range(len(samples) - 1, -1, -1) if abs(samples[i]) > 330), 0)
    return last / SAMPLE_RATE


def word_times(text: str, events: list) -> list[dict]:
    """Asigna a cada palabra visible el primer evento de voz que cae en ella."""
    words, previous = [], 0.0
    for match in re.finditer(r"\S+", text):
        previous = next((t for position, t in events if match.start() <= position < match.end()), previous)
        words.append({"text": match[0], "t": previous})
    return words


def synthesize(texts: list[str], folder: Path, *, language: str = "es", voice: str = "", rate: int = 0) -> dict:
    """Escribe 1.wav, 2.wav… en `folder` y devuelve voz usada, fin y palabras de cada texto."""
    if sys.platform != "win32":
        raise VoiceError("La voz local solo funciona en Windows")
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        source = Path(temporary) / "texts.json"
        source.write_text(json.dumps(texts), encoding="utf-8")
        run = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
             "-File", str(Path(__file__).with_name("voice.ps1")), "-In", str(source), "-Out", str(folder),
             "-Language", language[:2], "-Rate", str(rate),
             *(["-Voice", voice] if voice else [])],
            capture_output=True, timeout=180,
        )
    if run.returncode == 3:
        wanted = f"«{voice}»" if voice else f"en el idioma {language}"
        raise VoiceError(f"No hay una voz de Windows {wanted}. Se instala en Configuración > Hora e idioma > Voz")
    if run.returncode:
        raise VoiceError("Falló la voz de Windows: " + run.stderr.decode("utf-8", "replace").strip()[:300])
    result = json.loads((folder / "words.json").read_text(encoding="utf-8"))
    return {
        "voice": result["voice"],
        "clips": [
            {"path": path, "end": _speech_end(path), "words": word_times(text, events)}
            for index, (text, events) in enumerate(zip(texts, result["words"], strict=True), 1)
            for path in [folder / f"{index}.wav"]
        ],
    }
