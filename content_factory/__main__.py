import argparse
import json
from pathlib import Path
from . import build_plan

def main() -> None:
    parser = argparse.ArgumentParser(description="Genera un plan audiovisual local.")
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = build_plan(args.source.read_text(encoding="utf-8"))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Plan local creado: {args.output}")

if __name__ == "__main__":
    main()
