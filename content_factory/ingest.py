"""Ingesta de Markdown: contenido por sección, fuentes, tamaño y datos sensibles.

El Studio (public/index.html) repite esta lógica en JavaScript y las pruebas
comparan ambos resultados. Por eso las expresiones regulares evitan `\\b`, `\\w` y
`\\d`, que no significan lo mismo en los dos lenguajes.
"""
import re
from pathlib import Path

from .contracts import SCHEMA

MAX_SOURCE = SCHEMA["$defs"]["brief"]["properties"]["source"]["maxLength"]
MAX_REFERENCES = SCHEMA["$defs"]["brief"]["properties"]["references"]["maxItems"]
MAX_BYTES = MAX_SOURCE * 4  # Un carácter UTF-8 ocupa hasta 4 bytes.
MAX_HEADING = 200

_SECRETS = [
    ("clave privada", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("clave de AWS", re.compile(r"(?<![A-Za-z0-9])(?:AKIA|ASIA)[0-9A-Z]{16}(?![A-Za-z0-9])")),
    ("token de GitHub", re.compile(r"gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{50}")),
    ("clave de API", re.compile(r"(?<![A-Za-z0-9])sk-[A-Za-z0-9_-]{20}|AIza[0-9A-Za-z_-]{35}")),
    ("token de Slack", re.compile(r"xox[abprs]-[A-Za-z0-9-]{10}")),
    ("token JWT", re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
]
# El grupo 1 es el valor, que se ignora si es un ejemplo evidente.
_VALUES = [
    ("credencial en una URL", re.compile(r"[a-z]+://[^\s/:@]+:([^\s/@]+)@")),
    ("contraseña o clave", re.compile(
        r"(?:password|passwd|secret|token|api[_-]?key|access[_-]?key|contraseña)[\"']?\s*[:=]\s*[\"']?([^\s\"',;]{8,})",
        re.I)),
]
_PLACEHOLDER = re.compile(
    r"^[<$\{\[(%]|^(?:your|tu|mi|my)[_-]|xxx|\*\*\*|\.\.\.|example|ejemplo|change|cambia|placeholder|^password$"
    r"|^(?:process|os|env|secrets|config|settings)\.", re.I)
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})")
_EMAIL_IGNORED = re.compile(r"^(?:git|noreply|no-reply)@|@(?:.+\.)?example\.(?:com|org|net)$", re.I)
_RUT = re.compile(r"(?<![0-9A-Za-z.-])([0-9]{1,2}\.?[0-9]{3}\.?[0-9]{3})-([0-9kK])(?![0-9A-Za-z-])")

_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_URL = re.compile(r"https?://[^\s<>()\[\]\"'`|]+")
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)(?:\s+#+)?$")
_FENCE = re.compile(r"^(`{3,}|~{3,})(.*)$")
_ITEM = re.compile(r"^(?:[-*+]|[0-9]+[.)])\s+(?:\[[ xX]\]\s+)?")
_SKIP = re.compile(r"^\||^#+$|^=+$|^(?:-\s*){3,}$|^(?:\*\s*){3,}$|^(?:_\s*){3,}$|^\[[^\]]+\]:\s")


class SourceError(ValueError):
    """La documentación no se puede usar. El mensaje nunca incluye el dato sensible."""


def _is_rut(body: str, digit: str) -> bool:
    total = sum(int(n) * (2 + i % 6) for i, n in enumerate(reversed(body.replace(".", ""))))
    return "0123456789K0"[11 - total % 11] == digit.upper()


def find_sensitive(source: str) -> list[dict]:
    """Devuelve tipo y línea de cada posible dato sensible, sin su valor."""
    found = []
    for number, line in enumerate(source.split("\n"), 1):
        kinds = [kind for kind, pattern in _SECRETS if pattern.search(line)]
        kinds += [
            kind for kind, pattern in _VALUES
            if any(not _PLACEHOLDER.search(match[1]) for match in pattern.finditer(line))
        ]
        if any(not _EMAIL_IGNORED.search(match[0]) for match in _EMAIL.finditer(line)) \
                and "credencial en una URL" not in kinds:
            kinds.append("correo electrónico")
        if any(_is_rut(match[1], match[2]) for match in _RUT.finditer(line)):
            kinds.append("RUT")
        found += [{"kind": kind, "line": number} for kind in kinds]
    return found


def _clean(text: str) -> str:
    text = _IMAGE.sub("", text)
    text = re.sub(r"\[([^\]]*)\](?:\([^)]*\)|\[[^\]]*\])", r"\1", text)
    text = re.sub(r"<!--.*?-->|</?[A-Za-z][^>]*>", "", text)
    text = _URL.sub("", text)
    text = re.sub(r"[`*]|__|~~", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text if any(char.isalnum() for char in text) else ""


def _short(text: str, words: int = 8) -> str:
    return " ".join(text.split(" ")[:words]).rstrip(".,;:")[:MAX_HEADING]


def parse(markdown: str) -> dict:
    """Extrae título, secciones con sus líneas de origen y enlaces citados."""
    source = markdown.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    if not source.strip():
        raise SourceError("La documentación no puede estar vacía")
    if len(source) > MAX_SOURCE:
        raise SourceError(f"La documentación tiene {len(source)} caracteres y el máximo es {MAX_SOURCE}")
    sensitive = find_sensitive(source)
    if sensitive:
        detail = ", ".join(f"{item['kind']} (línea {item['line']})" for item in sensitive[:5])
        raise SourceError(f"Quita los posibles datos sensibles: {detail}")

    lines = source.split("\n")
    first = 0
    if lines[0].strip() == "---":  # Metadatos YAML.
        first = next((i + 1 for i, line in enumerate(lines) if i and line.strip() == "---"), 0)

    title, references, sections = "", [], []
    intro = {"heading": "", "start": 0, "end": 0, "chunks": []}
    section, fence, comment, joined = intro, "", False, False
    for number, raw in enumerate(lines[first:], first + 1):
        line = raw.strip()
        mark = _FENCE.match(line)
        if fence:
            if mark and mark[1].startswith(fence) and not mark[2].strip():
                fence = ""
            section["end"] = number
            continue
        if comment:
            comment = "-->" not in line
            continue
        if mark:
            fence, joined = mark[1], False
            section["end"] = number
            continue
        if line.startswith("<!--") and "-->" not in line:
            comment = True
            continue
        for url in _URL.findall(_IMAGE.sub("", line)):
            url = re.sub(r"[.,;:!?*]+$", "", url)
            if url not in references and len(references) < MAX_REFERENCES:
                references.append(url)
        if not line:
            joined = False
            continue
        heading = _HEADING.match(line)
        if heading:
            joined = False
            text = _clean(heading[2])[:MAX_HEADING]
            if len(heading[1]) > 2 or not text:
                section["end"] = number
            elif len(heading[1]) == 1 and not title and not sections:
                title, intro["start"], intro["end"] = text, number, number
            else:
                section = {"heading": text, "start": number, "end": number, "chunks": []}
                sections.append(section)
            continue
        section["end"] = number
        if _SKIP.search(line):
            joined = False
            continue
        line = re.sub(r"^(?:>\s*)+", "", line)
        item = bool(_ITEM.match(line))
        text = _clean(_ITEM.sub("", line))
        if not text:
            continue
        if joined and not item:
            section["chunks"][-1]["text"] += " " + text
            section["chunks"][-1]["end"] = number
        else:
            section["chunks"].append({"text": text, "start": number, "end": number})
        joined = True

    for part in [intro, *sections]:
        for chunk in part["chunks"]:
            if not re.search(r"[.!?:;…]$", chunk["text"]):
                chunk["text"] += "."
    if sections:
        if intro["chunks"]:
            intro["heading"] = title or _short(intro["chunks"][0]["text"])
            intro["start"] = intro["start"] or intro["chunks"][0]["start"]
            sections.insert(0, intro)
    elif intro["chunks"]:  # Sin subtítulos, cada párrafo es una sección.
        sections = [
            {"heading": _short(chunk["text"]), "start": chunk["start"], "end": chunk["end"], "chunks": [chunk]}
            for chunk in intro["chunks"]
        ]
    elif title:
        sections = [{**intro, "heading": title}]
    else:
        raise SourceError("La documentación no tiene texto para explicar")
    return {
        "source": source,
        "title": (title or sections[0]["heading"])[:120],
        "references": references,
        "sections": [
            {
                "heading": part["heading"],
                "text": " ".join(chunk["text"] for chunk in part["chunks"]),
                "start": part["start"],
                "end": part["end"],
            }
            for part in sections
        ],
    }


def read_source(path: Path) -> str:
    size = path.stat().st_size
    if size > MAX_BYTES:
        raise SourceError(f"El archivo pesa {size} bytes y el máximo es {MAX_BYTES}")
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise SourceError("El archivo no es texto UTF-8") from None
