import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from content_factory import build_plan
from content_factory.ingest import MAX_BYTES, MAX_SOURCE, SourceError, find_sensitive, parse, read_source

README = """---
title: metadatos
---
# Proyecto **Demo**
![logo](https://img.example.com/logo.png) [![CI](https://img.example.com/ci.svg)](https://ci.example.com/run)

Convierte `Markdown` en
video. Ver [la guía](https://docs.example.com/guia).
<!-- nota interna
que no se narra -->

## Instalación
```bash
## esto es un comentario de código
pip install demo
```
- Descarga el paquete
- Ejecuta *setup*

### Detalle
| a | b |
|---|---|
Texto final: https://docs.example.com/fin.

## Uso ##
"""
# El Studio debe dar el mismo resultado con estas entradas: ver test_studio.py.
SOURCES = [
    README,
    README.replace("\n", "\r\n"),
    "\ufeff# RAG",
    "Primer párrafo sin título.\n\nSegundo párrafo, más largo que ocho palabras para recortar el nombre.\n\n1. uno\n2) dos",
    "## Solo\n> cita\n> sigue\n\n# Otra\n🚀 Ñandú",
    "# T\n## A\n" + "palabra " * 200,
    "# T\n````\n```\n## no\n````\n## sí\n~~~\nsin cierre",
    "```\nsolo código\n```",
    "  \n",
    "🚀" * 15001,
    "x" * (MAX_SOURCE + 1),
    "# T\npassword = hunter2hunter2\ncontacto: ana@empresa.cl",
    "# T\nRUT 12.345.678-5 y 12.345.678-9",
    "Documento ficticio de prueba. Contacto: prueba@example.com.",
    "# T\n```\nnoreply@example.org\n```",
    "# T\nClona git@github.com:org/repo.git y usa postgres://user:password@db.example.com/x",
    "# T\npostgres://app:s3creta99@db.example.com/x y ana@example.net",
]


class IngestTests(unittest.TestCase):
    def test_readme(self):
        document = parse(README)
        self.assertEqual(document["title"], "Proyecto Demo")
        intro, install, use = document["sections"]
        self.assertEqual(intro["text"], "Convierte Markdown en video. Ver la guía.")
        self.assertEqual(install["heading"], "Instalación")
        self.assertEqual(install["text"], "Descarga el paquete. Ejecuta setup. Texto final:")
        self.assertEqual((use["heading"], use["text"]), ("Uso", ""))
        self.assertEqual(document["references"], [
            "https://ci.example.com/run", "https://docs.example.com/guia", "https://docs.example.com/fin",
        ])

    def test_source_lines_point_to_the_original(self):
        lines = README.split("\n")
        for section in parse(README)["sections"]:
            self.assertIn(section["heading"].split()[0], lines[section["start"] - 1])

    def test_narration_uses_content_and_fits(self):
        scenes = build_plan("# T\n## A\nUna frase corta. " + "larga " * 300, duration_seconds=30)["script"]["scenes"]
        self.assertEqual(scenes[0]["narration"], "Una frase corta.")
        scenes = build_plan("# T\n## A\n" + "larga " * 300, duration_seconds=30)["script"]["scenes"]
        self.assertEqual(len(scenes[0]["narration"].split()), 63)

    def test_limits(self):
        self.assertTrue(parse("x" * MAX_SOURCE))
        for source in ("", "x" * (MAX_SOURCE + 1), "```\ncódigo\n```"):
            with self.assertRaises(SourceError):
                parse(source)

    def test_sensitive_data(self):
        # Valores armados por partes para no activar detectores de secretos.
        cases = {
            "clave privada": "-----BEGIN RSA PRIVATE" + " KEY-----",
            "clave de AWS": "AKIA" + "A1" * 8,
            "token de GitHub": "ghp_" + "a1" * 18,
            "clave de API": "sk-" + "a1" * 12,
            "token de Slack": "xoxb-" + "1234567890",
            "token JWT": "eyJ" + "a" * 12 + "." + "b" * 12 + "." + "c" * 12,
            "credencial en una URL": "postgres://app:s3creta99@db.local/x",
            "contraseña o clave": '"DB_PASSWORD": "s3creta-larga"',
            "correo electrónico": "Escribe a ana@empresa.cl",
            "RUT": "RUT 12.345.678-5",
        }
        for kind, line in cases.items():
            with self.subTest(kind):
                self.assertEqual(find_sensitive("# T\n" + line), [{"kind": kind, "line": 2}])
                with self.assertRaises(SourceError) as caught:
                    parse("# T\n" + line)
                self.assertNotIn(line, str(caught.exception))

    def test_examples_are_not_sensitive(self):
        for line in (
            "API_KEY=<tu-clave>", "password: ${DB_PASSWORD}", "token = os.environ['TOKEN']",
            "git@github.com:org/repo.git", "12.345.678-9", "2026-12-23",
            "https://user:password@host/x", "postgres://user:password@db.example.com/x", "El token vence en una hora", "secret: change-me-now",
        ):
            with self.subTest(line):
                self.assertEqual(find_sensitive(line), [])

    def test_example_emails_are_rejected(self):
        # Regresión: se aceptaban y llegaban a la narración y al prompt.
        for email in ("prueba@example.com", "a.b@mail.example.org", "x@example.net", "noreply@empresa.cl", "NO-REPLY@EMPRESA.CL"):
            with self.subTest(email):
                with self.assertRaises(SourceError) as caught:
                    build_plan(f"Documento ficticio de prueba. Contacto: {email}.")
                self.assertIn("correo electrónico (línea 1)", str(caught.exception))
                self.assertNotIn(email, str(caught.exception))

    def test_email_next_to_url_credential(self):
        found = find_sensitive("postgres://app:s3creta99@db.example.com/x y ana@example.net")
        self.assertEqual([item["kind"] for item in found], ["credencial en una URL", "correo electrónico"])

    def test_cli_rejects_email_without_output(self):
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / "a.md", Path(folder) / "plan.json"
            source.write_text("# T\nContacto: prueba@example.com", encoding="utf-8")
            run = subprocess.run(
                [sys.executable, "-m", "content_factory", str(source), "--output", str(output)],
                capture_output=True, cwd=Path(__file__).resolve().parents[1], timeout=30,
            )
            self.assertNotEqual(run.returncode, 0)
            self.assertNotIn(b"prueba@example.com", run.stdout + run.stderr)
            self.assertFalse(output.exists())

    def test_read_source(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.md"
            path.write_bytes(b"\xef\xbb\xbf# T")
            self.assertEqual(read_source(path), "# T")
            path.write_bytes(b"\xff\xfe#")
            with self.assertRaises(SourceError):
                read_source(path)
            path.write_bytes(b"x" * (MAX_BYTES + 1))
            with self.assertRaises(SourceError):
                read_source(path)


if __name__ == "__main__":
    unittest.main()
