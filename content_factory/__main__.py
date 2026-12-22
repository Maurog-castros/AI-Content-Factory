import argparse
import json
from pathlib import Path
from . import build_plan

def main() -> None:
    parser = argparse.ArgumentParser(description="Genera un plan audiovisual local.")
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--audience", default="Profesionales de tecnología")
    parser.add_argument("--duration", type=int, default=60, help="Segundos, de 30 a 60")
    parser.add_argument("--format", choices=["9:16", "16:9", "1:1"], default="9:16")
    args = parser.parse_args()
    try:
        result = build_plan(
            args.source.read_text(encoding="utf-8"),
            audience=args.audience,
            duration_seconds=args.duration,
            video_format=args.format,
        )
    except ValueError as error:
        raise SystemExit(f"No se generó el plan: {error}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Plan local creado: {args.output}")

if __name__ == "__main__":
    main()
