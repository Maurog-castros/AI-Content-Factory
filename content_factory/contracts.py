"""Contrato de proyecto: validación contra el esquema y reglas entre campos.

El esquema JSON es la fuente única de la estructura. Aquí viven las reglas que
JSON Schema no expresa bien y las transiciones de estado.
"""
import json
import math
import re
from pathlib import Path

SCHEMA = json.loads(
    (Path(__file__).parent / "schemas" / "project.schema.json").read_text(encoding="utf-8")
)
SCHEMA_VERSION = SCHEMA["properties"]["schema_version"]["const"]

PROJECT_TRANSITIONS = {
    "draft": {"approved"},
    "approved": {"draft", "producing"},
    "producing": {"in_review", "failed"},
    "in_review": {"draft", "approved", "done"},
    "failed": {"draft", "approved"},
    "done": set(),
}
JOB_TRANSITIONS = {
    "pending": {"running", "cancelled"},
    "running": {"succeeded", "failed", "cancelled"},
    "failed": {"pending"},
    "succeeded": set(),
    "cancelled": set(),
}

_ANNOTATIONS = {"$schema", "$defs", "title", "description"}
_KEYWORDS = {
    "$ref", "anyOf", "const", "enum", "type", "required", "properties", "additionalProperties",
    "items", "minItems", "maxItems", "pattern", "maxLength", "minimum", "maximum",
}
_TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "null": lambda v: v is None,
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v),
}


class ContractError(ValueError):
    """El documento no cumple el contrato. `errors` contiene todos los problemas."""

    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


def _same(a, b) -> bool:
    return type(a) is type(b) and a == b


def _check(value, schema: dict, path: str) -> list[str]:
    unknown = set(schema) - _KEYWORDS - _ANNOTATIONS
    if unknown:  # Evita que una regla nueva del esquema se ignore en silencio.
        raise NotImplementedError(f"Palabras clave sin soporte: {sorted(unknown)}")
    if "$ref" in schema:
        return _check(value, SCHEMA["$defs"][schema["$ref"].rsplit("/", 1)[1]], path)
    if "anyOf" in schema:
        options = [_check(value, option, path) for option in schema["anyOf"]]
        return [] if any(not errors for errors in options) else options[0]
    if "const" in schema and not _same(value, schema["const"]):
        return [f"{path}: debe ser {json.dumps(schema['const'])}"]
    if "enum" in schema and not any(_same(value, option) for option in schema["enum"]):
        return [f"{path}: debe ser uno de {', '.join(map(str, schema['enum']))}"]
    if "type" in schema and not _TYPES[schema["type"]](value):
        return [f"{path}: debe ser de tipo {schema['type']}"]

    errors = []
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        errors += [f"{path}.{key}: falta" for key in schema.get("required", []) if key not in value]
        if schema.get("additionalProperties") is False:
            errors += [f"{path}.{key}: campo desconocido" for key in value if key not in properties]
        for key, rule in properties.items():
            if key in value:
                errors += _check(value[key], rule, f"{path}.{key}")
    elif isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            errors.append(f"{path}: requiere al menos {schema['minItems']} elemento(s)")
        if len(value) > schema.get("maxItems", math.inf):
            errors.append(f"{path}: admite hasta {schema['maxItems']} elementos")
        for index, item in enumerate(value):
            errors += _check(item, schema.get("items", {}), f"{path}[{index}]")
    elif isinstance(value, str):
        # En Python `$` acepta un salto de línea final; `\Z` no.
        if "pattern" in schema and not re.search(re.sub(r"\$$", r"\\Z", schema["pattern"]), value):
            errors.append(f"{path}: está vacío o tiene un formato inválido")
        if len(value) > schema.get("maxLength", math.inf):
            errors.append(f"{path}: supera {schema['maxLength']} caracteres")
    elif isinstance(value, (int, float)):
        if value < schema.get("minimum", -math.inf):
            errors.append(f"{path}: mínimo {schema['minimum']}")
        if value > schema.get("maximum", math.inf):
            errors.append(f"{path}: máximo {schema['maximum']}")
    return errors


def _duplicates(items: list[dict]) -> list[str]:
    ids = [item["id"] for item in items]
    return sorted({item for item in ids if ids.count(item) > 1})


def _check_rules(project: dict) -> list[str]:
    errors = []
    script, scenes, jobs = project["script"], project["script"]["scenes"], project["jobs"]
    total = sum(scene["duration_seconds"] for scene in scenes)
    expected = project["brief"]["duration_seconds"]
    if total != expected:
        errors.append(f"$.script.scenes: suman {total} s y el brief pide {expected} s")
    last_line = project["brief"]["source"].count("\n") + 1
    for index, scene in enumerate(scenes):
        lines = scene["source_lines"]
        if lines and not lines["start"] <= lines["end"] <= last_line:
            errors.append(f"$.script.scenes[{index}].source_lines: fuera del material de origen")
    errors += [f"$.script.scenes: id repetido {item}" for item in _duplicates(scenes)]
    errors += [f"$.jobs: id repetido {item}" for item in _duplicates(jobs)]
    if project["state"] != "draft":
        for index, scene in enumerate(scenes):
            for field in ("narration", "visual_prompt"):
                if not scene[field].strip():
                    errors.append(f"$.script.scenes[{index}].{field}: solo puede estar vacío en un borrador")

    scene_ids = {scene["id"] for scene in scenes}
    for index, job in enumerate(jobs):
        path = f"$.jobs[{index}]"
        if job["script_version"] > script["version"]:
            errors.append(f"{path}.script_version: posterior al guion actual")
        # Un trabajo de un guion anterior puede apuntar a una escena que ya no existe.
        if job["script_version"] == script["version"] and job["scene_id"] not in scene_ids | {None}:
            errors.append(f"{path}.scene_id: no existe en el guion")
        if job["kind"] == "visual" and job["scene_id"] is None:
            errors.append(f"{path}.scene_id: obligatorio en trabajos visuales")
        if (job["state"] == "failed") != (job["error"] is not None):
            errors.append(f"{path}.error: obligatorio si falla y nulo en otro caso")
        if job["state"] == "succeeded" and not job["artifacts"]:
            errors.append(f"{path}.artifacts: un trabajo exitoso requiere al menos uno")
        if project["mode"] == "dry-run" and job["cost"]["amount"] != 0:
            errors.append(f"{path}.cost: dry-run no puede registrar costos")
    return errors


def validate(project) -> list[str]:
    """Devuelve los problemas encontrados. Lista vacía si el proyecto es válido."""
    return _check(project, SCHEMA, "$") or _check_rules(project)


def ensure_valid(project) -> dict:
    errors = validate(project)
    if errors:
        raise ContractError(errors)
    return project


def _transition(item: dict, target: str, table: dict, **changes) -> dict:
    if target not in table[item["state"]]:
        raise ContractError([f"Transición inválida: {item['state']} → {target}"])
    return {**item, **changes, "state": target}


def transition_project(project: dict, target: str) -> dict:
    """Devuelve una copia en el nuevo estado, ya validada."""
    return ensure_valid(_transition(ensure_valid(project), target, PROJECT_TRANSITIONS))


def transition_job(job: dict, target: str, **changes) -> dict:
    """Devuelve una copia del trabajo. Sus reglas se comprueban al validar el proyecto."""
    return _transition(job, target, JOB_TRANSITIONS, **changes)
