#!/usr/bin/env python3
"""Sube la ficha de store/store.json a Roblox con Open Cloud.

    python publish.py <juego>                          # plan: qué se haría; no toca nada
    python publish.py <juego> --remote                 # lee lo que hay hoy en Roblox; no cambia nada
    python publish.py <juego> --apply                  # sube y crea (solo después del sí del usuario)
    ... --only icon,thumbnails,abtest,passes,products,listing

Lo subido no se puede borrar: ni las imágenes, ni los pases, ni los productos.

Dos formas de autenticarse (--auth studio|key; por defecto key si existe ROBLOX_API_KEY):
  studio  el MCP de Roblox Studio (%LOCALAPPDATA%\\Roblox\\mcp.bat) con el juego abierto y los permisos
          activados en Assistant Settings → MCP Permissions, incluida la carpeta store/final del juego.
  key     una API key de Creator Hub en ROBLOX_API_KEY, restringida a la experiencia.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import store

SECTIONS = ("listing", "icon", "thumbnails", "abtest", "passes", "products")
SOLD = {
    "pass": {"section": "passes", "base": "/game-passes/v1/universes/{universe}/game-passes", "scope": "game-pass",
             "list": "gamePasses", "id": "gamePassId"},
    "product": {"section": "products", "base": "/developer-products/v2/universes/{universe}/developer-products",
                "scope": "developer-product", "list": "developerProducts", "id": "productId"},
}
ASSET_SCOPES = ["asset:read", "asset:write"]
HOME_API = "/thumbnail-personalization-api/v1/universes/{universe}"
HOME_SCOPES = ["universe.thumbnail:read", "universe.thumbnail:write"]
NOT_CONNECTED = "No Roblox Studio instances are connected"


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(f"{status}: {message}")
        self.status = status


# ------------------------------------------------------------------ transportes
# call(method, endpoint, scopes, body=None, fields=None, files=None, filler=None) → dict
#   body: JSON. fields + files: multipart (fields con valor dict se mandan como JSON).
#   filler: un archivo cualquiera para los multipart sin archivo (solo lo usa el MCP).

class StudioTransport:
    def __init__(self, universe: int):
        bat = Path(os.environ.get("LOCALAPPDATA", "")) / "Roblox" / "mcp.bat"
        if not bat.exists():
            raise ApiError(0, f"no encuentro {bat}: abre Roblox Studio con el MCP activado o usa ROBLOX_API_KEY")
        self.proc = subprocess.Popen(["cmd", "/c", str(bat)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL)
        self.lines: queue.Queue = queue.Queue()
        threading.Thread(target=lambda: [self.lines.put(line) for line in self.proc.stdout], daemon=True).start()
        self.next_id = 0
        self._send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                  "clientInfo": {"name": "roblox-publisher", "version": "1"}})
        self._send("notifications/initialized", notify=True)
        self.studio = self._pick(universe)

    def _send(self, method, params=None, notify=False, timeout=240):
        message = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            message["params"] = params
        if not notify:
            self.next_id += 1
            message["id"] = self.next_id
        self.proc.stdin.write((json.dumps(message) + "\n").encode())
        self.proc.stdin.flush()
        if notify:
            return None
        end = time.time() + timeout
        while time.time() < end:
            try:
                reply = json.loads(self.lines.get(timeout=1))
            except (queue.Empty, ValueError):
                continue
            if reply.get("id") == self.next_id:
                return reply
        raise ApiError(0, f"el MCP no respondió a {method}")

    def _tool(self, name: str, arguments: dict) -> str:
        for _ in range(5):  # la conexión con Studio se corta un momento de vez en cuando
            reply = self._send("tools/call", {"name": name, "arguments": arguments})
            content = (reply.get("result") or {}).get("content") or [{}]
            text = content[0].get("text", "")
            if NOT_CONNECTED in text + json.dumps(reply.get("error") or ""):
                time.sleep(3)
                continue
            if reply.get("error"):
                raise ApiError(0, f"{name}: {reply['error']}")
            return text
        raise ApiError(0, "Studio no está conectado")

    def _pick(self, universe: int) -> str:
        for _ in range(10):  # recién arrancado, el MCP tarda en ver a Studio
            studios = json.loads(self._tool("list_roblox_studios", {}) or "{}").get("studios", [])
            for studio in studios:
                if str(studio.get("universeId")) == str(universe):  # los permisos se dan por juego
                    return studio["id"]
            time.sleep(3)
        raise ApiError(0, f"ningún Studio abierto es de la experiencia {universe}: abre uno de sus places")

    def call(self, method, endpoint, scopes, body=None, fields=None, files=None, filler=None) -> dict:
        # El MCP solo arma multipart si hay un archivo; sin él mandaría JSON. La parte de relleno la ignora el API.
        if fields is not None and not files and filler:
            files = [("unused", filler)]
        arguments = {"studio_id": self.studio, "method": method, "endpoint": endpoint, "scopes": scopes}
        if fields is not None or files:
            arguments["body"] = json.dumps(fields or {})
            if files:
                arguments["files"] = [{"name": name, "path": path.resolve().as_posix()} for name, path in files]
        elif body is not None:
            arguments["body"] = json.dumps(body)
        text = self._tool("open_cloud_invoke", arguments)
        status = re.search(r"->\s*(\d{3})", text)
        if not status or int(status.group(1)) >= 300:
            raise ApiError(int(status.group(1)) if status else 0, f"{method} {endpoint}: {text[:400]}")
        start = text.find("{", status.end())  # create/update de portada responden con un texto: no hay objeto
        return json.loads(text[start:]) if start >= 0 else {}

    def close(self):
        self.proc.kill()


def multipart(fields: dict, files: list) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    body = bytearray()
    for name, value in fields.items():
        text = json.dumps(value) if isinstance(value, dict) else str(value)
        body += f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{text}\r\n'.encode()
    for name, path in files:
        mime = "image/png" if path.suffix == ".png" else "image/jpeg"
        body += (f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{path.name}"\r\n'
                 f"Content-Type: {mime}\r\n\r\n").encode() + path.read_bytes() + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    return bytes(body), f"multipart/form-data; boundary={boundary}"


class KeyTransport:
    def __init__(self):
        self.key = os.environ.get("ROBLOX_API_KEY")
        if not self.key:
            raise ApiError(0, "falta la variable de entorno ROBLOX_API_KEY")

    def call(self, method, endpoint, scopes, body=None, fields=None, files=None, filler=None) -> dict:
        headers = {"x-api-key": self.key, "User-Agent": "roblox-factory-publisher"}
        data = None
        if fields is not None or files:
            data, headers["Content-Type"] = multipart(fields or {}, files or [])
        elif body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        request = urllib.request.Request("https://apis.roblox.com" + endpoint, data, headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=240) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            raise ApiError(exc.code, f"{method} {endpoint} (scopes {', '.join(scopes)}): "
                                     f"{exc.read()[:400].decode(errors='replace')}") from None
        reply = json.loads(raw) if raw.strip() else {}
        return reply if isinstance(reply, dict) else {"result": reply}

    def close(self):
        pass


# ------------------------------------------------------------------ qué cambió

def fingerprint(path: Path, *values) -> str:
    digest = hashlib.sha1(path.read_bytes())
    digest.update(json.dumps(values, sort_keys=True, ensure_ascii=False).encode())
    return digest.hexdigest()[:16]


def sold_fingerprint(path: Path, entry: dict) -> str:
    return fingerprint(path, entry.get("name"), entry.get("description"), entry.get("price"))


def listing_fingerprint(listing: dict) -> str:
    return hashlib.sha1(json.dumps([listing.get("name"), listing.get("description")]).encode()).hexdigest()[:16]


def previews_fingerprint(game: Path, data: dict) -> str:
    items = [(fingerprint(store.final_path(game, e)), e.get("alt")) for e in data["images"]
             if e["kind"] == "thumbnail" and store.final_path(game, e).exists()]
    return hashlib.sha1(json.dumps(items).encode()).hexdigest()[:16]


def home_entries(game: Path, data: dict) -> list[dict]:
    return [e for e in data["images"] if e.get("home") and store.final_path(game, e).exists()]


def abtest_fingerprint(game: Path, data: dict) -> str:
    items = [fingerprint(store.final_path(game, e)) for e in home_entries(game, data)]
    return hashlib.sha1(json.dumps(items).encode()).hexdigest()[:16]


def drafts(game: Path, data: dict) -> list[str]:
    """Imágenes con marca de agua (Pollinations): sirven para elegir la idea, no para subirlas."""
    return [e["id"] for e in data["images"]
            if (store.picked(game, e) or Path()).name.startswith("pollinations") and store.final_path(game, e).exists()]


def plan(game: Path, data: dict, only: set[str]) -> list[tuple[str, str]]:
    """[(sección, descripción)] de lo que falta subir. No usa la red."""
    steps: list[tuple[str, str]] = []
    published = data.get("published") or {}
    listing = data.get("listing") or {}
    if "listing" in only and published.get("listing") != listing_fingerprint(listing):
        steps.append(("listing", f"cambiar nombre a «{listing.get('name')}» y la descripción "
                                 f"({len(listing.get('description') or '')} caracteres) del place {data.get('placeId')}"))
    thumbnails = []
    for entry in data["images"]:
        path = store.final_path(game, entry)
        if not path.exists():
            continue
        done = entry.get("published") or {}
        if entry["kind"] == "icon" and "icon" in only and done.get("hash") != fingerprint(path):
            steps.append(("icon", f"subir {path.name} y ponerlo como icono del juego"))
        elif entry["kind"] == "thumbnail":
            thumbnails.append(path.name)
        elif entry["kind"] in SOLD:
            section = SOLD[entry["kind"]]["section"]
            if section in only and done.get("hash") != sold_fingerprint(path, entry):
                verb = "actualizar" if done.get("id") else "crear (o actualizar si ya existe con ese nombre)"
                price = f"en venta a {entry['price']} Robux" if entry.get("price") else "sin precio, fuera de venta"
                steps.append((section, f"{verb} el {entry['kind']} «{entry.get('name')}», {price}"))
    if "thumbnails" in only and thumbnails and published.get("previews") != previews_fingerprint(game, data):
        steps.append(("thumbnails", f"REEMPLAZAR toda la lista de miniaturas por: {', '.join(thumbnails)}"))
    home = home_entries(game, data)
    if "abtest" in only and len(home) >= store.HOME_MIN and published.get("abtest") != abtest_fingerprint(game, data):
        steps.append(("abtest", "comparar en la portada de Roblox (REEMPLAZA las que estén activas): "
                                f"{', '.join(e['id'] for e in home)}"))
    return steps


# ------------------------------------------------------------------ subir

def upload_image(api, owner: dict, path: Path, name: str) -> str:
    request = {"assetType": "Image", "displayName": name[:50], "description": name[:50],
               "creationContext": {"creator": owner, "assetPrivacy": "OpenUse"}}
    reply = api.call("POST", "/assets/v1/assets", ASSET_SCOPES, fields={"request": request},
                     files=[("fileContent", path)])
    operation = reply.get("operationId") or str(reply.get("path") or "").split("/")[-1]
    if not operation:
        raise ApiError(0, f"{name}: la subida no devolvió una operación: {reply}")
    for _ in range(60):
        status = api.call("GET", f"/assets/v1/operations/{operation}", ASSET_SCOPES)
        if status.get("done"):
            asset = (status.get("response") or {}).get("assetId")
            if not asset:
                raise ApiError(0, f"{name}: rechazada: {status.get('error') or status}")
            return str(asset)
        time.sleep(3)
    raise ApiError(0, f"{name}: la subida no terminó; vuelve a intentarlo en un rato")


def upload_home_thumbnail(api, universe: int, path: Path) -> str:
    base = HOME_API.format(universe=universe) + "/thumbnails/uploads"
    reply = api.call("POST", base, HOME_SCOPES, fields={}, files=[("files", path)])
    operations = list((reply.get("fileToOperationIdDict") or {}).values())
    if not operations:
        raise ApiError(0, f"{path.name}: la subida no devolvió una operación: {reply}")
    for _ in range(60):
        status = api.call("GET", f"{base}/status?operationIds={urllib.request.quote(str(operations[0]))}", HOME_SCOPES)
        done = (status.get("uploadThumbnailStatusDict") or {}).get(str(operations[0]))
        if done:
            if done.get("moderationStatus") == "Rejected" or not done.get("homepageThumbnailId"):
                raise ApiError(0, f"{path.name}: rechazada: {done}")
            return str(done["homepageThumbnailId"])
        time.sleep(3)
    raise ApiError(0, f"{path.name}: la subida no terminó; vuelve a intentarlo en un rato")


def owner_of(api, data: dict) -> dict:
    if data.get("creator"):
        return data["creator"]
    universe = api.call("GET", f"/cloud/v2/universes/{data['universeId']}", ["universe:read"])
    for field, key in (("user", "userId"), ("group", "groupId")):
        if universe.get(field):
            return {key: universe[field].split("/")[-1]}
    raise ApiError(0, 'no sé quién es el dueño: pon "creator": {"userId": "..."} en store.json')


def list_sold(api, universe: int, kind: str) -> list[dict]:
    spec = SOLD[kind]
    found, token = [], ""
    while True:
        query = "?pageSize=50" + (f"&pageToken={urllib.request.quote(token)}" if token else "")
        reply = api.call("GET", spec["base"].format(universe=universe) + "/creator" + query,
                         [f"{spec['scope']}:read"])
        found += reply.get(spec["list"]) or []
        token = reply.get("nextPageToken") or ""
        if not token or not reply.get(spec["list"]):
            return found


def publish_sold(api, game: Path, data: dict, entry: dict, existing: dict[str, int]) -> int:
    spec = SOLD[entry["kind"]]
    base = spec["base"].format(universe=data["universeId"])
    scopes = [f"{spec['scope']}:read", f"{spec['scope']}:write"]
    path = store.final_path(game, entry)
    done = entry.get("published") or {}
    item = done.get("id") or existing.get(entry["name"])
    fields = {"name": entry["name"], "description": entry["description"]}
    if entry.get("price"):
        fields.update(price=str(entry["price"]), isForSale="true")
    elif not item:
        fields["isForSale"] = "false"
    if item:
        api.call("PATCH", f"{base}/{item}", scopes, fields=fields, files=[("imageFile", path)])
    else:
        reply = api.call("POST", base, scopes, fields=fields, files=[("imageFile", path)])
        item = reply.get(spec["id"])
        if not item:
            raise ApiError(0, f"{entry['name']}: la creación no devolvió {spec['id']}: {reply}")
    entry["published"] = {"id": int(item), "hash": sold_fingerprint(path, entry)}
    return int(item)


def apply(api, game: Path, data: dict, only: set[str]) -> int:
    """Ejecuta el plan guardando el avance después de cada paso: se puede volver a correr si se corta."""
    steps = plan(game, data, only)
    sections = {section for section, _ in steps}
    published = data.setdefault("published", {})
    universe, place = data["universeId"], data["placeId"]
    failures: list[str] = []
    owner = owner_of(api, data) if sections & {"icon", "thumbnails"} else {}

    def attempt(label, action):
        try:
            action()
            print(f"  OK {label}")
        except ApiError as exc:
            print(f"  FALLÓ {label}: {exc}")
            failures.append(label)
        store.save(game, data)

    if "listing" in sections:
        def listing_step():
            listing = data["listing"]
            api.call("PATCH", f"/cloud/v2/universes/{universe}/places/{place}?updateMask=displayName,description",
                     ["universe.place:write"],
                     body={"displayName": listing["name"], "description": listing["description"]})
            published["listing"] = listing_fingerprint(listing)
        attempt("nombre y descripción", listing_step)

    if "icon" in sections:
        entry = next(e for e in data["images"] if e["kind"] == "icon")

        def icon_step():
            path = store.final_path(game, entry)
            asset = upload_image(api, owner, path, f"{data['listing']['name']} icon")
            api.call("PATCH", f"/assets/v1/assets/{place}?updateMask=icon", ASSET_SCOPES,
                     fields={"request": {"assetId": str(place), "icon": f"assets/{asset}"}}, filler=path)
            entry["published"] = {"imageAssetId": int(asset), "hash": fingerprint(path)}
        attempt("icono", icon_step)

    if "thumbnails" in sections:
        def thumbnails_step():
            previews = []
            for entry in data["images"]:
                path = store.final_path(game, entry)
                if entry["kind"] != "thumbnail" or not path.exists():
                    continue
                done = entry.get("published") or {}
                if done.get("hash") != fingerprint(path):
                    asset = upload_image(api, owner, path, f"{data['listing']['name']} {entry['id']}")
                    entry["published"] = {"imageAssetId": int(asset), "hash": fingerprint(path)}
                    store.save(game, data)
                previews.append({"asset": f"assets/{entry['published']['imageAssetId']}",
                                 "altText": entry.get("alt") or data["listing"]["name"]})
            api.call("PATCH", f"/assets/v1/assets/{place}?updateMask=previews", ASSET_SCOPES,
                     fields={"request": {"assetId": str(place), "previews": previews}},
                     filler=next(store.final_path(game, e) for e in data["images"]
                                 if e["kind"] == "thumbnail" and store.final_path(game, e).exists()))
            published["previews"] = previews_fingerprint(game, data)
        attempt("miniaturas", thumbnails_step)

    if "abtest" in sections:
        def abtest_step():
            thumbnails = []
            for entry in home_entries(game, data):
                path = store.final_path(game, entry)
                done = entry.get("home_published") or {}
                if done.get("hash") != fingerprint(path):
                    done = {"id": upload_home_thumbnail(api, universe, path), "hash": fingerprint(path)}
                    entry["home_published"] = done
                    store.save(game, data)
                thumbnails.append(done["id"])
            base = HOME_API.format(universe=universe) + "/personalization"
            configs = api.call("GET", f"{base}?status=Active", HOME_SCOPES).get("personalizedConfigs") or []
            if configs:  # actualizar conserva las estadísticas de la configuración activa
                api.call("POST", f"{base}/update", HOME_SCOPES,
                         body={"id": configs[0]["id"], "homepageThumbnailIds": thumbnails})
            else:
                api.call("POST", f"{base}/create", HOME_SCOPES, body={"homepageThumbnailIds": thumbnails})
            published["abtest"] = abtest_fingerprint(game, data)
        attempt("prueba A/B de portada", abtest_step)

    ids: list[str] = []
    for kind, spec in SOLD.items():
        if spec["section"] not in sections:
            continue
        try:
            existing = {item["name"]: item[spec["id"]] for item in list_sold(api, universe, kind)}
        except ApiError as exc:  # sin la lista no se crea nada: podría duplicarse
            print(f"  FALLÓ listar {spec['section']}: {exc}")
            failures.append(spec["section"])
            continue
        for entry in data["images"]:
            path = store.final_path(game, entry)
            if entry["kind"] != kind or not path.exists():
                continue
            if (entry.get("published") or {}).get("hash") == sold_fingerprint(path, entry):
                continue
            attempt(f"{kind} «{entry['name']}»",
                    lambda e=entry: ids.append(f"| {e['id']} | {publish_sold(api, game, data, e, existing)} |"))

    if ids:
        print("\nIDs para el código del juego (los carga roblox-game-builder):\n| key | id |\n| --- | --- |")
        print("\n".join(ids))
    if failures:
        print(f"\nQuedó sin hacer: {', '.join(failures)}. Corrige y vuelve a correr: lo hecho no se repite.")
    return 1 if failures else 0


def show_remote(api, data: dict) -> None:
    universe, place = data["universeId"], data["placeId"]
    for label, read in (
        ("place", lambda: api.call("GET", f"/cloud/v2/universes/{universe}/places/{place}", ["universe.place:read"])),
        ("miniaturas", lambda: api.call("GET", f"/assets/v1/assets/{place}?readMask=previews", ASSET_SCOPES)),
        ("portada A/B", lambda: api.call("GET", HOME_API.format(universe=universe) + "/personalization?status=Active",
                                          HOME_SCOPES)),
        ("passes", lambda: list_sold(api, universe, "pass")),
        ("products", lambda: list_sold(api, universe, "product")),
    ):
        try:
            print(f"{label}: {json.dumps(read(), ensure_ascii=False)}")
        except ApiError as exc:
            print(f"{label}: no se pudo leer ({exc})")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("game", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--remote", action="store_true")
    parser.add_argument("--only", help=f"secciones separadas por coma: {', '.join(SECTIONS)}")
    parser.add_argument("--auth", choices=["studio", "key"])
    args = parser.parse_args(argv)
    only = {item.strip() for item in args.only.split(",")} if args.only else set(SECTIONS)
    if only - set(SECTIONS):
        parser.error(f"secciones desconocidas: {', '.join(sorted(only - set(SECTIONS)))}")
    game = args.game.resolve()
    try:
        errors, _, pending = store.check(game)
        data = store.load(game)
    except store.StoreError as exc:
        print(f"ERROR {exc}")
        return 1
    if errors:
        print("\n".join(f"ERROR {message}" for message in errors))
        return 1
    if not args.remote:
        steps = plan(game, data, only)
        print("Plan:" if steps else "Nada que subir.")
        for _, step in steps:
            print(f"- {step}")
        for message in pending:
            print(f"PENDIENTE {message}")
        if not args.apply:
            print("\nNada cambió. Lo que se sube no se puede borrar: --apply solo con el sí del usuario.")
            return 0
        if not steps:
            return 0
        if drafts(game, data):
            print(f"ERROR borradores con marca de agua, genera su versión final: {', '.join(drafts(game, data))}")
            return 1
    if not data.get("universeId") or not data.get("placeId"):
        print("ERROR faltan universeId y placeId en store.json")
        return 1
    auth = args.auth or ("key" if os.environ.get("ROBLOX_API_KEY") else "studio")
    api = None
    try:
        api = KeyTransport() if auth == "key" else StudioTransport(data["universeId"])
        if args.remote:
            show_remote(api, data)
            return 0
        return apply(api, game, data, only)
    except ApiError as exc:
        print(f"ERROR {exc}")
        return 1
    finally:
        if api:
            api.close()


if __name__ == "__main__":
    sys.exit(main())
