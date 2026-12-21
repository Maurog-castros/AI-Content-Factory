"""Seed de planificación; no cambia tarjetas existentes ni reintenta escrituras."""
import argparse
import json
import os
from pathlib import Path
from urllib.parse import quote, urlparse
from urllib.request import Request, build_opener, HTTPRedirectHandler

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    p.add_argument("--board", help="Slug exacto del tablero")
    args = p.parse_args()
    plan = json.loads((Path(__file__).resolve().parents[1] / "planning/backlog.json").read_text(encoding="utf-8"))
    base = os.environ["KANBAN_API_URL"].rstrip("/")
    if urlparse(base).scheme != "https":
        raise ValueError("Se requiere HTTPS")
    key = os.environ["KANBAN_API_KEY"]
    opener = build_opener(NoRedirect())
    def call(method, path="", body=None):
        req = Request(base + path, method=method,
                      headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
                      data=None if body is None else json.dumps(body).encode("utf-8"))
        with opener.open(req, timeout=20) as response:
            return json.load(response)
    root = call("GET")
    hits = [b for b in root["boards"] if (b["slug"] == args.board if args.board else b["name"] == plan["board"])]
    if len(hits) > 1 or (args.board and not hits):
        raise SystemExit("Tablero ambiguo o inaccesible. Verifique --board y permisos.")
    if not hits:
        if not root["agent"].get("canCreate"):
            raise SystemExit("Sin permiso para crear el tablero. Cree uno y asigne rol editor.")
        print("Crear tablero:", plan["board"])
        if not args.apply:
            return
        board = call("POST", body={"name": plan["board"]})
    else:
        board = hits[0]
    if board.get("role") != "editor":
        raise SystemExit("Se requiere rol editor.")
    prefix = "/" + quote(board["slug"], safe="")
    current = call("GET", prefix)
    lanes = {}
    for lane in current["lists"]:
        if lane["title"] in lanes:
            raise SystemExit("Hay títulos de columnas duplicados; resolver antes de continuar.")
        lanes[lane["title"]] = lane
    all_cards = [card for lane in current["lists"] for card in lane.get("cards", [])]
    for name in plan["columns"]:
        if name not in lanes:
            print("Crear columna:", name)
            if args.apply:
                lanes[name] = call("POST", prefix + "/lists", {"title": name})
    for task in plan["tasks"]:
        title = f'{task["id"]} | {task["title"]}'
        if any(card["title"].startswith(task["id"] + " |") for card in all_cards):
            continue
        print("Crear tarjeta:", title, "→", task["status"])
        if not args.apply:
            continue
        done = task["status"] == "Hecho"
        handoff = {
            "objective": task["acceptance"],
            "action": "Registrar la tarjeta desde el backlog versionado del proyecto.",
            "result": "Base inicial disponible en el repositorio." if done else "Trabajo pendiente; no se declara implementado.",
            "evidence": "https://github.com/Maurog-castros/AI-Content-Factory",
            "blockers": "Sin bloqueos identificados al planificar.",
            "next": "Revisar evidencia disponible y mantener seguimiento." if done else "Ejecutar la tarea y verificar el criterio de aceptación."
        }
        call("POST", prefix + "/cards", {
            "list": lanes[task["status"]]["id"],
            "card": {"title": title, "description": f'Fase: {task["phase"]}\nAceptación: {task["acceptance"]}', "completed": done},
            "handoff": handoff
        })
    print("Tablero:", board["slug"])

if __name__ == "__main__":
    main()
