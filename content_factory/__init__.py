"""AI Content Factory — MVP local y determinista."""
from dataclasses import asdict, dataclass

@dataclass(frozen=True)
class Scene:
    narration: str
    visual_prompt: str
    duration_seconds: int = 5

def build_plan(markdown: str) -> dict:
    lines = [line.strip() for line in markdown.splitlines() if line.strip()]
    if not lines:
        raise ValueError("La documentación no puede estar vacía")
    title = lines[0].lstrip("# ").strip() or "Tema técnico"
    sections = [line.lstrip("# ").strip() for line in lines[1:] if line.startswith("## ")]
    topics = sections[:6] or [title]
    return {
        "schema_version": 1,
        "mode": "dry-run",
        "title": title,
        "scenes": [
            asdict(Scene(f"Explicar: {topic}", f"Educational technical visualization of {topic}"))
            for topic in topics
        ],
        "requires_human_review": True,
    }
