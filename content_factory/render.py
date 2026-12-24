"""Convierte un proyecto aprobado en MP4 con herramientas locales y sin costo.

python -m content_factory.render proyecto.json --approve
"""
import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import voice as local_voice
from .contracts import ContractError, ensure_valid, transition_job, transition_project
from .ingest import SourceError, parse

FPS = 30
LEAD = 0.4  # Pausa antes de hablar en cada escena.
TAIL = 0.2
SIZES = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080)}
MAX_RATE = 3  # Más rápido deja de entenderse bien.
MAX_TERMS = 3
CAPTION_CHARS = 22
STOPWORDS = set("""
a al algo algunos ante antes aquí así aun aunque cada como con contra cual cuando de del desde donde dos el ella ellas
ellos en entre era es esa esas ese eso esos esta estas este esto estos está están forma fue ha hace hacia han hasta hay
la las le les lo los luego mediante menos mientras mismo mucho muy más ni no nos o otra otras otro otros para pero poco
por porque puede pueden puedes que quien se sea sean ser si siempre sin sobre solo son su sus también tan tanto tiene
tienen todo todos tu tus un una uno unos vez y ya cuyo cuya qué cómo cuándo dónde sí ej etc usa usan utiliza permite
permiten proporciona proporcionan nuevo nueva mejor mayor primer primera requiere requieren
""".split())


class RenderError(RuntimeError):
    pass


def allocate(needed: list[float], current: list[int]) -> list[int] | None:
    """Duraciones enteras con la misma suma en las que cabe la voz, o None si no cabe."""
    minimum = [max(1, -int(-value // 1)) for value in needed]
    spare = sum(current) - sum(minimum)
    if spare < 0:
        return None
    if all(have >= need for have, need in zip(current, minimum)):
        return list(current)
    result = list(minimum)
    for _ in range(spare):  # El tiempo libre va a la escena más ajustada.
        index = min(range(len(result)), key=lambda i: (result[i] - needed[i], i))
        result[index] += 1
    return result


def captions(words: list[dict]) -> list[list[dict]]:
    """Agrupa palabras en líneas cortas que respetan la puntuación."""
    lines, closed = [], True
    for word in words:
        length = sum(len(item["text"]) + 1 for item in lines[-1]) if lines else 0
        if closed or length + len(word["text"]) > CAPTION_CHARS:
            lines.append([])
        lines[-1].append(word)
        closed = word["text"][-1] in ".,;:?!…"
    return lines


def key_terms(words: list[dict], heading: str, source: str, title: str = "") -> list[dict]:
    """Palabras destacadas de la narración, en orden y con su segundo. Heurística, sin modelos."""
    def normal(text):
        return re.sub(r"^\W+|\W+$", "", text)

    marked = {normal(word).lower() for span in re.findall(r"`([^`\n]+)`|\*\*([^*\n]+)\*\*", source)
              for word in " ".join(span).split()}
    frequency = Counter(re.findall(r"[^\W\d_]{4,}", source.lower()))
    used = {item.lower().rstrip("s") for item in re.findall(r"\w+", f"{heading} {title}")}
    best = {}
    for word in words:
        text = normal(word["text"])
        lower = text.lower()
        if len(text) < (3 if lower in marked else 4) or len(text) > 24 or lower in STOPWORDS \
                or lower not in marked and (lower.rstrip("s") in used or lower.endswith("mente")):
            continue
        if lower.rstrip("s") in best:
            continue
        score = 6 * (lower in marked) + min(frequency[lower], 4) + min(len(text), 12) / 4
        best[lower.rstrip("s")] = (score, word["t"], text)
    # Lo que el autor destacó en negrita o código pesa más que cualquier otra palabra.
    chosen = [item for item in best.values() if item[0] >= 6]
    top = sorted(chosen if len(chosen) > 1 else best.values(), key=lambda item: (-item[0], item[1]))[:MAX_TERMS]
    return [{"text": text, "t": t} for _, t, text in sorted(top, key=lambda item: item[1])]


def build_scenes(project: dict, clips: list[dict], durations: list[int]) -> list[dict]:
    """Datos que dibuja scene.js. Los tiempos son relativos a cada escena."""
    source = project["brief"]["source"]
    try:
        headings = {section["start"]: section["heading"] for section in parse(source)["sections"]}
    except SourceError:
        headings = {}
    scenes = []
    for scene, clip, seconds in zip(project["script"]["scenes"], clips, durations, strict=True):
        words = [{"text": word["text"], "t": round(LEAD + word["t"], 3)} for word in clip["words"]]
        lines = scene["source_lines"]
        heading = headings.get(lines["start"], "") if lines else ""
        scenes.append({
            "heading": heading or " ".join(scene["narration"].split()[:5]).rstrip(".,;:"),
            "seconds": seconds,
            "speech_end": round(LEAD + clip["end"], 3),
            "terms": key_terms(words, heading, source, project["brief"]["title"]),
            "captions": captions(words),
        })
    return scenes


def subtitles(scenes: list[dict]) -> str:
    def clock(value):
        ms = round(value * 1000)
        return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"

    blocks, start = [], 0
    for scene in scenes:
        lines = scene["captions"]
        for index, line in enumerate(lines):
            end = lines[index + 1][0]["t"] if index + 1 < len(lines) else min(scene["speech_end"] + 0.5, scene["seconds"])
            text = " ".join(word["text"] for word in line)
            blocks.append(f"{len(blocks) + 1}\n{clock(start + line[0]['t'])} --> {clock(start + end)}\n{text}\n")
        start += scene["seconds"]
    return "\n".join(blocks)


def _find(names: list[str], paths: list[str], message: str) -> str:
    for name in names:
        if found := shutil.which(name):
            return found
    for path in paths:
        if Path(os.path.expandvars(path)).is_file():
            return os.path.expandvars(path)
    raise RenderError(message)


def find_browser() -> str:
    return _find(
        ["chrome", "google-chrome", "chromium", "msedge"],
        [rf"{root}\{app}" for app in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe")
         for root in ("%ProgramFiles%", "%ProgramFiles(x86)%", "%LocalAppData%")],
        "Se necesita Chrome o Edge para dibujar el video",
    )


def draw_frames(data: dict, folder: Path, browser: str) -> None:
    """Chrome dibuja los fotogramas y los entrega a un servidor que solo escucha en este equipo."""
    total = data["frames"]
    token, finished, failure = secrets.token_urlsafe(16), threading.Event(), []
    received, lock = set(), threading.Lock()
    script = Path(__file__).with_name("scene.js").read_text(encoding="utf-8")
    # `<` escapado para que ningún texto pueda cerrar la etiqueta script.
    values = json.dumps(data).replace("<", "\\u003c")
    page = ("<!doctype html><meta charset=utf-8><script>const code=" + json.dumps(script).replace("<", "\\u003c") + ",data=" + values + """;
const url=URL.createObjectURL(new Blob([code],{type:'text/javascript'})),base=location.href;
for(let k=0;k<data.workers;k++){const w=new Worker(url);w.onerror=e=>fetch(base+'error',{method:'POST',body:e.message+' (línea '+e.lineno+')'});w.postMessage({data,k,base})}
</script>""").encode()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def reply(self, status, body=b"", kind="text/plain"):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == f"/{token}/":
                self.reply(200, page, "text/html")
            else:
                self.reply(404)

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            prefix, _, name = self.path.rpartition("/")
            if prefix != f"/{token}":
                return self.reply(404)
            if name.isdecimal() and int(name) < total:
                (folder / f"{int(name):05}.jpg").write_bytes(body)
                with lock:
                    received.add(int(name))
                    if len(received) == total:
                        finished.set()
            else:
                failure.append(body.decode("utf-8", "replace")[:300])
                finished.set()
            self.reply(204)

    class Server(ThreadingHTTPServer):
        def handle_error(self, request, client_address):
            # Al cerrar el navegador se cortan sus conexiones; es lo esperado.
            if not isinstance(sys.exc_info()[1], ConnectionError):
                super().handle_error(request, client_address)

    server = Server(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        process = subprocess.Popen(
            [browser, "--headless=new", "--no-first-run", "--disable-extensions", "--disable-background-timer-throttling",
             "--disable-renderer-backgrounding", f"--user-data-dir={profile}",
             f"http://127.0.0.1:{server.server_port}/{token}/"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            # Se corta si pasan 60 s sin un fotograma nuevo.
            before = -1
            while not finished.wait(60) and len(received) != before:
                before = len(received)
        finally:
            process.terminate()
            process.wait(15)
            server.shutdown()
            server.server_close()
    if failure:
        raise RenderError(f"Falló el dibujo: {failure[0]}")
    if len(received) != total:
        raise RenderError(f"El navegador entregó {len(received)} de {total} fotogramas")


def _ffmpeg(ffmpeg: str, *arguments: str) -> None:
    run = subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", *arguments], capture_output=True, timeout=600)
    if run.returncode:
        raise RenderError("Falló FFmpeg: " + run.stderr.decode("utf-8", "replace").strip()[-300:])


def speak(project: dict, folder: Path, voice: str) -> tuple[dict, list[int]]:
    """Genera la voz y acelera solo si no cabe en la duración pedida."""
    scenes = project["script"]["scenes"]
    texts = [scene["narration"] for scene in scenes]
    for rate in range(MAX_RATE + 1):
        result = local_voice.synthesize(texts, folder, language=project["brief"]["language"], voice=voice, rate=rate)
        durations = allocate([LEAD + clip["end"] + TAIL for clip in result["clips"]],
                             [scene["duration_seconds"] for scene in scenes])
        if durations:
            return result, durations
    spoken = sum(clip["end"] for clip in result["clips"])
    raise RenderError(f"La narración dura {spoken:.0f} s y no cabe en {project['brief']['duration_seconds']} s: acórtala")


def make_video(project: dict, output: Path, voice: str = "") -> tuple[dict, list[str]]:
    """Produce MP4, WAV y SRT. Devuelve el proyecto en revisión y los avisos."""
    project = transition_project(project, "producing")
    # Cada producción lleva un número para no repetir identificadores.
    number = 1 + sum(job["kind"] == "edit" for job in project["jobs"])
    jobs = [
        {"id": f"{kind}-{number}", "kind": kind, "provider": provider, "scene_id": None, "script_version": 0,
         "state": "pending", "attempts": 0, "cost": {"amount": 0, "currency": "USD"}, "error": None, "artifacts": []}
        for kind, provider in (("voice", local_voice.NAME), ("edit", "local-ffmpeg"))
    ]
    previous, notes, step = project["jobs"], [], 0
    audio, srt = output.with_suffix(".wav"), output.with_suffix(".srt")

    def finish(state):
        for job in jobs:
            job["script_version"] = project["script"]["version"]
        return transition_project({**project, "jobs": previous + jobs}, state)

    try:
        ffmpeg = _find(["ffmpeg"], [], "Se necesita FFmpeg en el PATH")
        browser = find_browser()
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
            work = Path(temporary)
            jobs[0] = transition_job(jobs[0], "running", attempts=1)
            speech, durations = speak(project, work / "voice", voice)
            if durations != [scene["duration_seconds"] for scene in project["script"]["scenes"]]:
                notes.append(f"Se ajustó la duración de las escenas a la voz: {', '.join(map(str, durations))} s")
                script = project["script"]
                project = {**project, "script": {
                    "version": script["version"] + bool(previous),
                    "scenes": [{**scene, "duration_seconds": seconds}
                               for scene, seconds in zip(script["scenes"], durations, strict=True)],
                }}
            total = sum(durations)
            spoken = sum(clip["end"] for clip in speech["clips"])
            if spoken < total * 0.6:
                notes.append(f"La voz ocupa {spoken:.0f} de {total} s: agrega narración o usa una duración menor")
            clips = speech["clips"]
            delays = [round((sum(durations[:i]) + LEAD) * 1000) for i in range(len(clips))]
            graph = "".join(f"[{i}:a]aresample=48000,adelay={delay}:all=1[a{i}];" for i, delay in enumerate(delays))
            graph += "".join(f"[a{i}]" for i in range(len(clips)))
            graph += (f"amix=inputs={len(clips)}:normalize=0,highpass=f=70,loudnorm=I=-15:TP=-1.5:LRA=9,"
                      f"aresample=48000,apad,atrim=0:{total}[a]")
            _ffmpeg(ffmpeg, *(part for clip in clips for part in ("-i", str(clip["path"]))),
                    "-filter_complex", graph, "-map", "[a]", "-ac", "1", str(audio))
            jobs[0] = transition_job(jobs[0], "succeeded", artifacts=[audio.name])

            step = 1
            jobs[1] = transition_job(jobs[1], "running", attempts=1)
            scenes = build_scenes(project, clips, durations)
            width, height = SIZES[project["brief"]["format"]]
            frames = work / "frames"
            frames.mkdir()
            draw_frames({
                "title": project["brief"]["title"], "width": width, "height": height, "fps": FPS,
                "frames": total * FPS, "workers": max(1, min(4, (os.cpu_count() or 2) // 2)), "scenes": scenes,
            }, frames, browser)
            srt.write_text(subtitles(scenes), encoding="utf-8")
            _ffmpeg(ffmpeg, "-framerate", str(FPS), "-i", str(frames / "%05d.jpg"), "-i", str(audio),
                    "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-crf", "18",
                    "-preset", "fast", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                    "-c:a", "aac", "-b:a", "160k", "-t", str(total), "-movflags", "+faststart", str(output))
            jobs[1] = transition_job(jobs[1], "succeeded", artifacts=[output.name, srt.name])
    except (RenderError, local_voice.VoiceError, OSError, subprocess.SubprocessError) as error:
        message = str(error)[:1000] or type(error).__name__
        if jobs[step]["state"] == "pending":
            jobs[step] = transition_job(jobs[step], "running", attempts=1)
        jobs[step] = transition_job(jobs[step], "failed", error=message)
        if step == 0:
            jobs[1] = transition_job(jobs[1], "cancelled")
        return finish("failed"), notes
    return finish("in_review"), notes


def main() -> None:
    parser = argparse.ArgumentParser(description="Genera el video de un proyecto, sin proveedores ni costo.")
    parser.add_argument("project", type=Path, help="JSON de la CLI o del Studio")
    parser.add_argument("--output", type=Path, help="MP4 de salida (por defecto, junto al JSON)")
    parser.add_argument("--approve", action="store_true", help="Confirma que una persona revisó y aprueba el guion")
    parser.add_argument("--voice", default="", help="Nombre de una voz de Windows")
    args = parser.parse_args()
    output = args.output or args.project.with_suffix(".mp4")
    if output.suffix.lower() != ".mp4":
        raise SystemExit("La salida debe terminar en .mp4")
    try:
        project = ensure_valid(json.loads(args.project.read_text(encoding="utf-8-sig")))
        if args.approve and project["state"] != "approved":
            project = transition_project(project, "approved")
        if project["state"] != "approved":
            raise SystemExit("Revisa la narración del JSON y repite el comando con --approve para aprobar el guion")
        print("Generando video…", flush=True)
        project, notes = make_video(project, output, args.voice)
    except (OSError, ValueError) as error:
        raise SystemExit(f"No se generó el video: {error}")
    args.project.write_text(json.dumps(project, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for note in notes:
        print(f"Aviso: {note}")
    if project["state"] == "failed":
        raise SystemExit("No se generó el video: " + next(job["error"] for job in reversed(project["jobs"]) if job["error"]))
    print(f"Video creado: {output}. Queda en revisión humana.")


if __name__ == "__main__":
    main()
