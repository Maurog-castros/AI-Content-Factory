"""AI Content Factory — MVP local y determinista."""
from uuid import NAMESPACE_URL, uuid5

from .contracts import SCHEMA_VERSION, ensure_valid

MAX_TOPIC = 200


def build_plan(
    markdown: str,
    *,
    audience: str = "Profesionales de tecnología",
    duration_seconds: int = 60,
    video_format: str = "9:16",
) -> dict:
    lines = [line.strip() for line in markdown.splitlines() if line.strip()]
    if not lines:
        raise ValueError("La documentación no puede estar vacía")
    title = lines[0].lstrip("# ").strip()[:120] or "Tema técnico"
    sections = [line.lstrip("# ").strip()[:MAX_TOPIC] for line in lines[1:] if line.startswith("## ")]
    topics = [section for section in sections if section][:6] or [title]
    base, extra = divmod(duration_seconds, len(topics))
    # El mismo brief produce siempre el mismo id.
    seed = "\n".join([markdown, audience, str(duration_seconds), video_format])
    return ensure_valid({
        "schema_version": SCHEMA_VERSION,
        "id": str(uuid5(NAMESPACE_URL, seed)),
        "mode": "dry-run",
        "state": "draft",
        "requires_human_review": True,
        "brief": {
            "title": title,
            "audience": audience,
            "language": "es",
            "duration_seconds": duration_seconds,
            "format": video_format,
            "source": markdown,
        },
        "script": {
            "version": 1,
            "scenes": [
                {
                    "id": f"scene-{index}",
                    "narration": f"Explicar: {topic}",
                    "visual_prompt": f"Educational technical visualization of {topic}",
                    "duration_seconds": base + (extra if index == len(topics) else 0),
                }
                for index, topic in enumerate(topics, 1)
            ],
        },
        "jobs": [],
    })
