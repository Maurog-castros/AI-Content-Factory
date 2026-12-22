"""Valida un proyecto exportado: python -m content_factory.validate archivo.json"""
import json
import sys
from pathlib import Path

from .contracts import validate


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Uso: python -m content_factory.validate archivo.json")
    try:
        errors = validate(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    except (OSError, ValueError) as error:
        raise SystemExit(f"No se pudo leer el archivo: {error}")
    if errors:
        raise SystemExit("\n".join(errors))
    print("Contrato válido")


if __name__ == "__main__":
    main()
