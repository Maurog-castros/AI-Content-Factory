import argparse
import json
from pathlib import Path

from . import DURATIONS, FORMATS, MAX_SCENES, build_plan
from .ingest import parse, read_source

def main() -> None:
    parser = argparse.ArgumentParser(description="Genera un plan audiovisual local.")
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--audience", default="Profesionales de tecnología", help="Por defecto: %(default)s")
    parser.add_argument("--duration", type=int, choices=DURATIONS, default=60, help="Segundos")
    parser.add_argument("--format", choices=FORMATS, default="9:16")
    args = parser.parse_args()
    try:
        source = read_source(args.source)
        result = build_plan(
            source,
            audience=args.audience,
            duration_seconds=args.duration,
            video_format=args.format,
        )
    except (OSError, ValueError) as error:
        raise SystemExit(f"No se generó el plan: {error}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    omitted = len(parse(source)["sections"]) - MAX_SCENES
    if omitted > 0:
        print(f"Aviso: se usaron las primeras {MAX_SCENES} secciones y quedaron fuera {omitted}")
    print(f"Plan local creado: {args.output}")

if __name__ == "__main__":
    main()
