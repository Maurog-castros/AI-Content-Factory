"""AI Content Factory — MVP local y determinista."""
import re
from uuid import NAMESPACE_URL, uuid5

from .contracts import SCHEMA, SCHEMA_VERSION, ensure_valid
from .ingest import parse

DURATIONS = SCHEMA["$defs"]["brief"]["properties"]["duration_seconds"]["enum"]
FORMATS = SCHEMA["$defs"]["brief"]["properties"]["format"]["enum"]
MAX_SCENES = 6
WORDS_PER_SECOND = 2.3  # Ritmo de locución estimado en español.


def draft_narration(heading: str, text: str, seconds: int) -> str:
    """Frases completas del texto original que caben en la duración de la escena."""
    if not text:
        return heading if re.search(r"[.!?…]$", heading) else heading + "."
    budget = int(seconds * WORDS_PER_SECOND)
    chosen, used = [], 0
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        words = len(sentence.split(" "))
        if used + words > budget:
            break
        chosen.append(sentence)
        used += words
    return (" ".join(chosen) or " ".join(text.split(" ")[:budget]) + "…")[:2000]


def build_plan(
    markdown: str,
    *,
    audience: str = "Profesionales de tecnología",
    duration_seconds: int = 60,
    video_format: str = "9:16",
) -> dict:
    document = parse(markdown)
    sections = document["sections"][:MAX_SCENES]
    base, extra = divmod(duration_seconds, len(sections))
    scenes = []
    for index, section in enumerate(sections, 1):
        seconds = base + (extra if index == len(sections) else 0)
        scenes.append({
            "id": f"scene-{index}",
            "narration": draft_narration(section["heading"], section["text"], seconds),
            "visual_prompt": f"Educational cinematic technical visualization of {section['heading']}, "
                             f"clear visual analogy, no text overlays, {video_format}",
            "duration_seconds": seconds,
            "source_lines": {"start": section["start"], "end": section["end"]},
        })
    # El mismo brief produce siempre el mismo id.
    seed = "\n".join([document["source"], audience, str(duration_seconds), video_format])
    return ensure_valid({
        "schema_version": SCHEMA_VERSION,
        "id": str(uuid5(NAMESPACE_URL, seed)),
        "mode": "dry-run",
        "state": "draft",
        "requires_human_review": True,
        "brief": {
            "title": document["title"],
            "audience": audience,
            "language": "es",
            "duration_seconds": duration_seconds,
            "format": video_format,
            "source": document["source"],
            "references": document["references"],
        },
        "script": {"version": 1, "scenes": scenes},
        "jobs": [],
    })
