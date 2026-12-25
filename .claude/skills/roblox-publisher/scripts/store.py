#!/usr/bin/env python3
"""Ficha de tienda de un juego de Roblox: textos, prompts e imágenes, a partir de store/store.json.

    python store.py check <juego>                      # revisa la ficha y lo que falta
    python store.py generate <juego> [--provider X] [--only icon,thumb_city] [--again] [--show]
    python store.py prompts <juego> [--only ...]       # store/PROMPTS.md para generar a mano
    python store.py sheet <juego> [--raw]              # hoja para revisar finales (o candidatas)
    python store.py finalize <juego> [--only ...]      # recorta a la medida exacta y pone el título

Candidatas en store/raw/<id>/, finales en store/final/<id>.(png|jpg), hoja en store/sheet.png.
Sale con código 1 si hay errores. Necesita Pillow para finalize y sheet.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import providers

# kind → (ancho final, alto final, ancho al generar, alto al generar)
KINDS = {
    "icon": (512, 512, 1024, 1024),
    "thumbnail": (1920, 1080, 1280, 720),
    "pass": (512, 512, 1024, 1024),
    "product": (512, 512, 1024, 1024),
}
SOLD = ("pass", "product")
NAME_MAX = 50
DESCRIPTION_MAX = 1000
THUMBNAILS_MAX = 10
HOME_MIN, HOME_MAX = 2, 5  # miniaturas que Roblox compara en la portada
# Marcas y juegos ajenos: en la ficha o en un prompt traen moderación o reclamos.
FOREIGN = ("gta", "grand theft auto", "rockstar", "fortnite", "minecraft", "call of duty", "pokemon", "nintendo",
           "marvel", "disney", "ferrari", "lamborghini", "porsche", "nissan", "bmw", "mercedes")
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")


class StoreError(Exception):
    pass


def load(game: Path) -> dict:
    path = game / "store" / "store.json"
    if not path.exists():
        raise StoreError(f"falta {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise StoreError(f"store/store.json no se puede leer: {exc}") from None
    if not isinstance(data, dict) or not isinstance(data.get("images"), list):
        raise StoreError("store/store.json debe ser un objeto con la lista 'images'")
    return data


def save(game: Path, data: dict) -> None:
    (game / "store" / "store.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def full_prompt(data: dict, entry: dict) -> str:
    parts = (entry.get("prompt"), entry.get("style", data.get("style")), data.get("avoid"))
    return " ".join(str(part).strip().rstrip(".") + "." for part in parts if part)


def candidates(game: Path, image_id: str) -> list[Path]:
    folder = game / "store" / "raw" / image_id
    return sorted((f for f in folder.glob("*") if f.suffix.lower() in IMAGE_SUFFIXES), key=lambda f: f.stat().st_mtime)


def final_path(game: Path, entry: dict) -> Path:
    suffix = ".jpg" if entry.get("kind") == "thumbnail" else ".png"  # una miniatura en PNG pasa los 3 MB
    return game / "store" / "final" / f"{entry['id']}{suffix}"


def picked(game: Path, entry: dict) -> Path | None:
    """La imagen elegida: 'pick' (nombre dentro de raw/<id>/ o ruta desde store/) o la única candidata."""
    choice = entry.get("pick")
    if choice:
        for path in (game / "store" / "raw" / entry["id"] / choice, game / "store" / choice):
            if path.is_file():
                return path
        return None
    found = candidates(game, entry["id"])
    return found[0] if len(found) == 1 else None


def foreign_terms(text: str) -> list[str]:
    return [term for term in FOREIGN if re.search(rf"\b{re.escape(term)}\b", text, re.IGNORECASE)]


def gdd_offers(game: Path) -> dict[str, str]:
    """key → kind de las tablas `key` | `productId` / `passId` del GDD ("Monetización seleccionada")."""
    gdd = game / "GDD.md"
    offers: dict[str, str] = {}
    if not gdd.exists():
        return offers
    kind = None
    for line in gdd.read_text(encoding="utf-8").splitlines():
        cells = [cell.strip().strip("`") for cell in line.strip().strip("|").split("|")]
        if not line.lstrip().startswith("|"):
            kind = None
        elif len(cells) > 1 and cells[0] == "key":
            kind = {"productId": "product", "passId": "pass"}.get(cells[1])
        elif kind and re.fullmatch(r"[A-Za-z0-9_]+", cells[0]):
            offers[cells[0]] = kind
    return offers


def check(game: Path) -> tuple[list[str], list[str], list[str]]:
    """(errores, advertencias, pendientes)."""
    data = load(game)
    errors: list[str] = []
    warnings: list[str] = []
    pending: list[str] = []
    for key in ("universeId", "placeId"):
        if not isinstance(data.get(key), int) or data[key] <= 0:
            pending.append(f"falta {key} (sin él no se puede subir)")

    listing = data.get("listing") or {}
    name, description = str(listing.get("name") or ""), str(listing.get("description") or "")
    if not name or len(name) > NAME_MAX:
        errors.append(f"listing.name es obligatorio y de hasta {NAME_MAX} caracteres ({len(name)})")
    if not description or len(description) > DESCRIPTION_MAX:
        errors.append(f"listing.description es obligatoria y de hasta {DESCRIPTION_MAX} caracteres ({len(description)})")
    for term in foreign_terms(f"{name}\n{description}"):
        errors.append(f"listing menciona una marca o juego ajeno: {term!r}")

    for term in foreign_terms(str(data.get("style") or "")):
        errors.append(f"style nombra una marca o juego ajeno: {term!r}")
    sent = [full_prompt(data, entry).lower() for entry in data["images"]]  # lo que recibe el generador
    if any("roblox" in text and "no roblox logo" not in text for text in sent):
        warnings.append("un prompt dice «Roblox» sin «No Roblox logo»: el generador puede pintar el logo")

    seen: set[str] = set()
    counts = {kind: 0 for kind in KINDS}
    for index, entry in enumerate(data["images"]):
        image_id = str(entry.get("id") or "")
        where = f"images[{image_id or index}]"
        if not re.fullmatch(r"[A-Za-z0-9_-]+", image_id) or image_id in seen:
            errors.append(f"{where}: 'id' debe ser único, con letras, números, _ o -")
            continue
        seen.add(image_id)
        kind = entry.get("kind")
        if kind not in KINDS:
            errors.append(f"{where}: 'kind' debe ser {', '.join(KINDS)}")
            continue
        counts[kind] += 1
        if not str(entry.get("prompt") or "").strip():
            errors.append(f"{where}: falta 'prompt'")
        for term in foreign_terms(f"{entry.get('prompt') or ''} {entry.get('style') or ''}"):
            errors.append(f"{where}: el prompt nombra una marca o juego ajeno: {term!r}")
        if kind == "thumbnail" and not entry.get("alt"):
            warnings.append(f"{where}: sin 'alt' (texto alternativo de la miniatura)")
        if kind in SOLD:
            title = str(entry.get("name") or "")
            if not title or len(title) > NAME_MAX:
                errors.append(f"{where}: 'name' es obligatorio y de hasta {NAME_MAX} caracteres")
            if not entry.get("description"):
                errors.append(f"{where}: falta 'description' (qué recibe el comprador)")
            price = entry.get("price")
            if price is None:
                pending.append(f"{where}: sin 'price'; se crearía fuera de venta (el precio lo decide el usuario)")
            elif not isinstance(price, int) or isinstance(price, bool) or price < 1:
                errors.append(f"{where}: 'price' debe ser un entero de 1 o más Robux")
        if not candidates(game, image_id) and not entry.get("pick"):
            pending.append(f"{where}: sin imágenes (store.py generate)")
        elif picked(game, entry) is None:
            pending.append(f"{where}: falta elegir una candidata en 'pick'")
        else:
            if picked(game, entry).name.startswith("pollinations"):
                warnings.append(f"{where}: la elegida es de Pollinations, que pone marca de agua")
            if not final_path(game, entry).exists():
                pending.append(f"{where}: sin imagen final (store.py finalize)")

    if counts["icon"] != 1:
        errors.append(f"hace falta exactamente un 'icon' (hay {counts['icon']})")
    if not 1 <= counts["thumbnail"] <= THUMBNAILS_MAX:
        errors.append(f"hacen falta entre 1 y {THUMBNAILS_MAX} miniaturas (hay {counts['thumbnail']})")
    home = [entry for entry in data["images"] if entry.get("home")]
    if any(entry.get("kind") != "thumbnail" for entry in home):
        errors.append("solo una miniatura puede llevar 'home'")
    if home and not HOME_MIN <= len(home) <= HOME_MAX:
        errors.append(f"la prueba de portada necesita entre {HOME_MIN} y {HOME_MAX} miniaturas con 'home' (hay {len(home)})")
    sold = {entry.get("id"): entry.get("kind") for entry in data["images"] if entry.get("kind") in SOLD}
    for key, kind in gdd_offers(game).items():
        if sold.get(key) != kind:
            errors.append(f"el GDD vende {key} ({kind}) y no está en 'images' con ese id y kind")
    return errors, warnings, pending


# ------------------------------------------------------------------ generar

def selected(data: dict, only: str | None) -> list[dict]:
    wanted = {item.strip() for item in (only or "").split(",") if item.strip()}
    unknown = wanted - {entry.get("id") for entry in data["images"]}
    if unknown:
        raise StoreError(f"ids que no están en la ficha: {', '.join(sorted(unknown))}")
    return [entry for entry in data["images"] if not wanted or entry.get("id") in wanted]


def cmd_generate(game: Path, args) -> int:
    data = load(game)
    browsers = providers.Browsers(show=args.show)
    failed = []
    try:
        for entry in selected(data, args.only):
            _, _, width, height = KINDS[entry["kind"]]
            prompt = full_prompt(data, entry)
            provider = args.provider or entry.get("provider") or providers.default_provider(width, height)
            reference = (game / entry["reference"]) if entry.get("reference") else None
            if reference and not reference.is_file():
                print(f"  {entry['id']}: no existe la referencia {entry['reference']}")
                failed.append(entry["id"])
                continue
            if reference and provider not in providers.BROWSERS:
                print(f"  {entry['id']}: {provider} no admite imagen de referencia; usa --provider gemini")
            # La huella del prompt va en el nombre: lo ya generado se salta y un prompt nuevo se genera solo.
            stem = f"{provider}_{hashlib.sha1(prompt.encode()).hexdigest()[:8]}"
            folder = game / "store" / "raw" / entry["id"]
            existing = list(folder.glob(f"{stem}_*"))
            if existing and not args.again:
                print(f"  {entry['id']}: ya hay candidatas de {provider} para este prompt")
                continue
            try:
                images = providers.generate(browsers, provider, prompt, width, height, reference)
            except Exception as exc:  # un fallo de red o de la página no corta el resto
                print(f"  {entry['id']}: FALLÓ con {provider}: {exc}")
                failed.append(entry["id"])
                continue
            folder.mkdir(parents=True, exist_ok=True)
            for number, content in enumerate(images, len(existing) + 1):
                path = folder / f"{stem}_{number}{providers.extension(content)}"
                path.write_bytes(content)
                print(f"  {entry['id']}: {path.relative_to(game).as_posix()}")
    finally:
        browsers.close()
    if failed:
        print(f"Sin generar: {', '.join(failed)}")
    return 1 if failed else 0


# ------------------------------------------------------------------ imágenes finales

def pillow():
    try:
        from PIL import Image, ImageDraw, ImageFont, ImageOps
    except ImportError:
        raise StoreError("falta Pillow: python -m pip install pillow") from None
    return Image, ImageDraw, ImageFont, ImageOps


def title_font(size: int, custom: str | None):
    _, _, ImageFont, _ = pillow()
    for name in (custom, "impact.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
        if name:
            try:
                return ImageFont.truetype(name, size)
            except OSError:
                continue
    raise StoreError("no encontré una fuente para el título; indica una en 'font'")


def draw_title(image, text: str, font_name: str | None, colors: list[str] | None = None, top: bool = False) -> None:
    """El título se pinta aquí porque los generadores escriben mal las letras. Con dos colores, en degradado."""
    Image, ImageDraw, _, _ = pillow()
    draw = ImageDraw.Draw(image)
    width, height = image.size
    lines = text.split("\n")
    size = int(height * (0.14 if width == height else 0.16))
    while size > 12:
        font = title_font(size, font_name)
        if max(draw.textlength(line, font=font) for line in lines) <= width * 0.9:
            break
        size -= 4
    stroke = max(2, size // 12)
    step = int(size * 1.1)
    first = int(height * 0.05) if top else height - int(height * 0.05) - len(lines) * step
    letters = Image.new("L", image.size, 0)
    mask = ImageDraw.Draw(letters)
    for number, line in enumerate(lines):
        position = (width / 2, first + number * step)
        draw.text(position, line, font=font, fill="black", stroke_width=stroke, stroke_fill="black", anchor="ma")
        mask.text(position, line, font=font, fill=255, anchor="ma")
    box = letters.getbbox()
    if not box:
        return
    start, end = (colors or ["white", "white"])[:2]
    across = Image.new("L", (256, 1))
    across.putdata(range(256))
    fill = Image.composite(Image.new("RGB", image.size, end), Image.new("RGB", image.size, start), across.resize(image.size))
    image.paste(fill, (0, 0), letters)


def cmd_finalize(game: Path, args) -> int:
    Image, _, _, ImageOps = pillow()
    data = load(game)
    missing = []
    for entry in selected(data, args.only):
        source = picked(game, entry)
        if source is None:
            missing.append(entry["id"])
            continue
        width, height, _, _ = KINDS[entry["kind"]]
        with Image.open(source) as original:
            image = ImageOps.fit(original.convert("RGB"), (width, height), Image.LANCZOS)
        if entry.get("title"):
            draw_title(image, entry["title"], entry.get("font"), entry.get("titleColors"),
                       entry.get("titlePosition") == "top")
        target = final_path(game, entry)
        target.parent.mkdir(parents=True, exist_ok=True)
        image.save(target, quality=92)
        print(f"  {entry['id']}: {target.relative_to(game).as_posix()} desde {source.name}")
    if missing:
        print(f"Sin elegir o sin imágenes: {', '.join(missing)}")
    cmd_sheet(game, argparse.Namespace(raw=False))
    return 1 if missing else 0


def cmd_sheet(game: Path, args) -> int:
    """Una sola imagen con todo, como se verá: círculo para pases y productos, icono también en chico."""
    Image, ImageDraw, ImageFont, ImageOps = pillow()
    data = load(game)
    tiles = []
    for entry in data["images"]:
        if args.raw:
            tiles += [(f"{entry['id']}/{path.name}", path, entry["kind"]) for path in candidates(game, entry["id"])]
        elif final_path(game, entry).exists():
            price = f"  R$ {entry['price']}" if entry.get("price") else ""
            tiles.append((f"{entry['id']}{price}", final_path(game, entry), entry["kind"]))
            if entry["kind"] == "icon":
                tiles.append((f"{entry['id']} a 150 px", final_path(game, entry), "small"))
    if not tiles:
        print("No hay imágenes para la hoja")
        return 1
    cell_w, cell_h, columns = 340, 280, 4
    sheet = Image.new("RGB", (cell_w * columns, cell_h * ((len(tiles) + columns - 1) // columns)), (32, 34, 40))
    draw = ImageDraw.Draw(sheet)
    for index, (label, path, kind) in enumerate(tiles):
        x, y = (index % columns) * cell_w, (index // columns) * cell_h
        with Image.open(path) as original:
            image = original.convert("RGB")
        image.thumbnail((150, 150) if kind == "small" else (320, 240), Image.LANCZOS)
        mask = None
        if kind in SOLD and not args.raw:  # Roblox los recorta en círculo
            mask = Image.new("L", image.size, 0)
            ImageDraw.Draw(mask).ellipse((0, 0, *image.size), fill=255)
        sheet.paste(image, (x + (cell_w - image.width) // 2, y + 8), mask)
        draw.text((x + 10, y + cell_h - 24), label[:52], fill="white", font=ImageFont.load_default(14))
    out = game / "store" / ("candidates.png" if args.raw else "sheet.png")
    sheet.save(out)
    print(f"Hoja: {out.relative_to(game).as_posix()}")
    return 0


def cmd_prompts(game: Path, args) -> int:
    """Para pegar a mano en cualquier generador: lo que todavía no tiene imagen (o lo pedido con --only)."""
    data = load(game)
    entries = [e for e in selected(data, args.only) if args.only or not candidates(game, e["id"])]
    if not entries:
        print("Todas las imágenes tienen candidatas; usa --only <id> para ver un prompt")
        return 0
    # Este archivo va en inglés, igual que los prompts: se pega entero en generadores y herramientas en inglés.
    lines = ["# Image prompts", "",
             "Paste each prompt into the generator, download the image and save it in the folder shown (any file name "
             "works). Then run `store.py finalize`: it crops to the exact size and adds the title.", ""]
    for entry in entries:
        folder = game / "store" / "raw" / entry["id"]
        folder.mkdir(parents=True, exist_ok=True)
        _, _, width, height = KINDS[entry["kind"]]
        shape = "square 1:1" if width == height else "wide 16:9 landscape"
        lines += [f"## {entry['id']}", "", f"Save to `store/raw/{entry['id']}/`", "", "```",
                  f"Generate a {shape} image. {full_prompt(data, entry)}", "```", ""]
    (game / "store" / "PROMPTS.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"store/PROMPTS.md: {len(entries)} prompts")
    return 0


def cmd_check(game: Path, args) -> int:
    errors, warnings, pending = check(game)
    for label, messages in (("ERROR", errors), ("AVISO", warnings), ("PENDIENTE", pending)):
        for message in messages:
            print(f"{label} {message}")
    print(f"{len(errors)} errores, {len(warnings)} avisos, {len(pending)} pendientes")
    return 1 if errors else 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["check", "generate", "prompts", "finalize", "sheet"])
    parser.add_argument("game", type=Path)
    parser.add_argument("--only", help="ids separados por coma")
    parser.add_argument("--provider", choices=providers.NAMES)
    parser.add_argument("--again", action="store_true", help="otra candidata aunque ya haya")
    parser.add_argument("--show", action="store_true", help="mostrar el navegador")
    parser.add_argument("--raw", action="store_true", help="sheet: las candidatas en vez de las finales")
    args = parser.parse_args(argv)
    commands = {"check": cmd_check, "generate": cmd_generate, "prompts": cmd_prompts, "finalize": cmd_finalize, "sheet": cmd_sheet}
    try:
        return commands[args.command](args.game.resolve(), args)
    except StoreError as exc:
        print(f"ERROR {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
