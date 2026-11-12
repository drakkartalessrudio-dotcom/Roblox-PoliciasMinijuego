#!/usr/bin/env python3
"""Revisa la interfaz de un juego de la fábrica contra las reglas del UI designer.

Uso:
    python check_ui.py <carpeta-del-juego>
    python check_ui.py <carpeta-del-juego> --json

Comprueba:
  - design/UI.md existe y cada pantalla que lista (`Screens/<Nombre>.luau`) existe;
    cada módulo de Screens aparece en UI.md;
  - src/client/UI/init.client.luau (entrada) y el kit en src/client/UI/Kit con su
    API; si este skill está instalado, avisa si el kit difiere de la plantilla, si
    Kit.modal no desplaza su contenido (el botón de cerrar quedaría fuera en celulares)
    y si no tiene modo compacto (Kit.compact, Kit.bindCompact: sin él, el HUD de PC se
    pisa con el chat y los controles en un celular en horizontal) ni Localize.luau y
    WorldText.luau (traduce los carteles y avisos que arma el servidor);
  - las pantallas colocan sus elementos raíz con el kit (Kit.slot, Kit.modal,
    Kit.toast o Kit.layer) y no crean ScreenGui ni botones sueltos, que quedarían
    fuera de las zonas seguras o sin tamaño táctil;
  - idiomas: el idioma base es inglés y el texto en inglés es la clave (Kit.t("Buy")). Las
    traducciones viven en src/shared/Strings.csv (Key, Source, Context, Example y una columna
    por idioma), que mantiene scripts/sync_strings.py. Revisa que exista, que no repita
    filas, que cada traducción conserve los marcadores {nombre} del Source, que cada texto
    del código tenga su fila y que ninguna pantalla tenga texto fijo sin Kit.t o en otro idioma;
    el texto del mundo (ActionText, ObjectText, .Text en el servidor) va en inglés con Text.mark;
  - src/shared/Theme.json tiene las fuentes y métricas que usa el kit;
  - los atributos que la UI lee existen en el servidor (SetAttribute) y el GDD
    documenta el "Estado para la UI".

Sale con código 1 si hay errores.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

KIT_TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "templates" / "src" / "client" / "UI" / "Kit"
KIT_API = {
    "init.luau": [],
    "Layout.luau": ["start", "refresh", "slot", "layer", "scale", "chatRect", "touchRects"],
    "Components.luau": ["panel", "label", "button", "modal", "toast", "tabs", "grid", "card", "status", "bindAttribute"],
    "Input.luau": ["preferred", "onChanged", "hint", "bindAction"],
}
# Funciones que los kits anteriores no tienen: su falta es un aviso, no un error, porque
# el juego sigue funcionando; se arregla copiando el kit de la plantilla.
KIT_API_RECOMMENDED = {
    "Layout.luau": ["compact", "bindCompact", "attachMenu"],
}
# Fuentes y métricas de Theme.json que usa el kit (check_art.py exige solo heading y body).
KIT_FONTS = ["heading", "body", "label", "number"]
KIT_METRICS = ["cornerRadius", "strokeThickness", "spacing", "panelTransparency", "minTouchTarget",
               "textSizeMin", "textSizeMax"]
# Archivos del kit que los kits anteriores no tienen: su falta es un aviso.
KIT_RECOMMENDED_FILES = ["Localize.luau", "WorldText.luau"]
STRINGS_FILE = Path("src") / "shared" / "Strings.csv"
# Columnas de Strings.csv que no son idiomas (las que exporta Studio incluidas).
STRINGS_CORE_COLUMNS = {"key", "source", "context", "example", "options", "start", "location"}
KEY_PATTERN = re.compile(r"^[a-z0-9_]+(\.[a-z0-9_]+)*$")
PLACEHOLDER = re.compile(r"\{([A-Za-z0-9_]+)\}")
# Texto del código: Kit.t("x"), Localize.t("x"), Text.mark("x") y las dos formas de Kit.tn("uno", "otros", n).
TEXT_CALL = re.compile(r"(?<!function )\b(?:Kit|Localize)\.(t|tn)\(\s*\"((?:[^\"\\\n]|\\.)*)\"(?:\s*,\s*\"((?:[^\"\\\n]|\\.)*)\")?|(?<!function )\bText\.mark\(\s*\"((?:[^\"\\\n]|\\.)*)\"")
# Un literal seguido de "-- @text": dato de texto que no puede llamar funciones (Config, LiveOps).
MARKED_TEXT = re.compile(r"""("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')\s*,?[ \t]*--[ \t]*@text\b""")
# Nombres de pestañas: Kit.tabs(padre, { "Missions", "Ascension" }); el kit los traduce al mostrarlos.
TABS_CALL = re.compile(r"\bKit\.tabs\(\s*[^,{}]+,\s*\{([^}]*)\}")
# Una clave explícita de la columna Key ("shop.open") tiene forma de identificador, no de frase.
EXPLICIT_KEY = re.compile(r"^[a-z0-9_]+(\.[a-z0-9_]+)+$")
# Texto de pantalla escrito a mano, sin pasar por Kit.t: text = "...", .Text = "...", Kit.toast("..."), Kit.modal("...").
BARE_TEXT = [
    re.compile(r"\b[Tt]ext\s*=\s*\"([^\"\n]*)\""),
    re.compile(r"\bKit\.(?:toast|modal)\(\s*\"([^\"\n]*)\""),
    re.compile(r"\bKit\.status\(\s*[^,]+,\s*\"[^\"\n]*\"\s*,\s*\"([^\"\n]*)\""),
]
STRING_LITERAL = re.compile(r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\\n]|\\.)*`")
# Letras que el inglés no usa: delatan texto fijo en español, portugués, francés, etc.
NON_ENGLISH = re.compile("[áéíóúüñÁÉÍÓÚÜÑ¿¡àèìòùâêîôûçãõäößÀÈÌÒÙÂÊÎÔÛÇÃÕÄÖ]")
# Texto del mundo que arma el servidor (ActionText, ObjectText, .Text = ...): en inglés y dentro de Text.mark.
WORLD_TEXT_ASSIGN = re.compile(r"\b(?:ActionText|ObjectText|Text)\s*=\s*([^\n]+)")
MARK_CALL = re.compile(r"\bText\.mark\(\s*\"(?:[^\"\\\n]|\\.)*\"(?:\s*,\s*\{[^}\n]*\})?\s*\)")
ROOT_PLACEMENT = re.compile(r"\bKit\.(?:slot|modal|toast|layer)\s*\(")


@dataclass
class Result:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def error(self, where: str, message: str) -> None:
        self.errors.append(f"{where}: {message}")

    def warn(self, where: str, message: str) -> None:
        self.warnings.append(f"{where}: {message}")


def strip_comments(code: str) -> str:
    code = re.sub(r"--\[(=*)\[.*?\]\1\]", "", code, flags=re.DOTALL)
    return re.sub(r"--[^\n]*", "", code)


def unescape(raw: str) -> str:
    """Texto de un literal de Luau sin sus escapes (\\n, \\", \\')."""
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), raw)


def normalize(text: str) -> str:
    return text.replace("\r\n", "\n")


def check_strings(game: Path, used: dict[str, str], result: Result) -> None:
    """Revisa src/shared/Strings.csv contra los textos que usa el código (el texto en inglés es la clave)."""
    where = STRINGS_FILE.as_posix()
    path = game / STRINGS_FILE
    if not path.exists():
        result.warn(
            where,
            "no existe: el texto de la UI no se puede traducir. El idioma base es inglés, el texto es la clave (Kit.t(\"Buy\")) y las traducciones van en Strings.csv; scripts/sync_strings.py lo crea y lo mantiene (ver references/localization.md)",
        )
        return
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        result.error(where, "no está en UTF-8: guárdalo como CSV UTF-8 (Excel suele guardar en Windows-1252 y rompe las tildes)")
        return
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        result.error(where, "está vacío")
        return
    header = [h.strip() for h in rows[0]]
    lowered = [h.lower() for h in header]
    if "source" not in lowered:
        result.error(where, "la cabecera necesita la columna Source (el texto en inglés)")
        return
    source_at = lowered.index("source")
    key_at = lowered.index("key") if "key" in lowered else None
    context_at = lowered.index("context") if "context" in lowered else None
    locales = [(i, h) for i, h in enumerate(header) if h and h.lower() not in STRINGS_CORE_COLUMNS]

    seen_keys: set[str] = set()
    seen_texts: set[tuple[str, str]] = set()
    sources: set[str] = set()
    explicit: set[str] = set()
    for number, row in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        row = row + [""] * (len(header) - len(row))
        key = row[key_at].strip() if key_at is not None else ""
        source = row[source_at]
        context = row[context_at] if context_at is not None else ""
        label = f"{where}:{number}"
        if not source.strip():
            result.error(label, "falta el texto Source (en inglés)")
            continue
        if key:
            if key in seen_keys:
                result.error(label, f"la clave {key!r} está repetida")
                continue
            seen_keys.add(key)
            explicit.add(key)
            if not KEY_PATTERN.match(key):
                result.warn(label, f"la clave {key!r} debería ir en minúsculas con puntos (por ejemplo shop.open)")
        if (source, context) in seen_texts:
            result.error(label, f"el texto {source[:40]!r} está repetido con el mismo Context")
            continue
        seen_texts.add((source, context))
        sources.add(source)
        if NON_ENGLISH.search(source):
            result.warn(label, f"el Source {source[:40]!r} tiene letras que el inglés no usa; el idioma base es inglés y las traducciones van en su columna")
        base = set(PLACEHOLDER.findall(source))
        for index, locale in locales:
            translated = row[index]
            if not translated.strip():
                continue
            found = set(PLACEHOLDER.findall(translated))
            if found - base:
                result.error(label, f"{source[:40]!r} [{locale}]: marcadores que el Source no tiene: {', '.join(sorted(found - base))}")
            if base - found:
                result.warn(label, f"{source[:40]!r} [{locale}]: falta el marcador {', '.join(sorted(base - found))} del Source")

    for index, locale in locales:
        empty = sum(1 for row in rows[1:] if any(c.strip() for c in row) and not (row + [""] * len(header))[index].strip())
        if empty:
            result.warn(where, f"[{locale}] {empty} textos sin traducir (se muestran en inglés): python sync_strings.py <juego> --pending {locale}")

    missing = sorted(t for t in used if t not in sources and t not in explicit and not EXPLICIT_KEY.match(t))
    for text_used in sorted(t for t in used if EXPLICIT_KEY.match(t) and t not in explicit):
        result.error(used[text_used], f"usa la clave {text_used!r}, que no está en la columna Key de Strings.csv")
    if missing:
        shown = ", ".join(repr(m[:30]) for m in missing[:3]) + (f" y {len(missing) - 3} más" if len(missing) > 3 else "")
        result.warn(where, f"{len(missing)} textos del código sin fila (se ven en inglés, sin traducir): {shown}; corre scripts/sync_strings.py")
    orphans = sorted(s for s in sources if s not in used)
    if orphans:
        shown = ", ".join(repr(o[:30]) for o in orphans[:3]) + (f" y {len(orphans) - 3} más" if len(orphans) > 3 else "")
        result.warn(where, f"{len(orphans)} filas sin uso en el código: {shown}; sync_strings.py --prune las quita (si el texto se pide por una variable, márcalo con Text.mark)")


def check_game(game: Path) -> Result:
    result = Result()
    ui_dir = game / "src" / "client" / "UI"
    doc = game / "design" / "UI.md"

    listed: set[str] = set()
    if not doc.exists():
        result.error("design/UI.md", "no existe")
    else:
        listed = set(re.findall(r"Screens/(\w+)\.luau", doc.read_text(encoding="utf-8")))
        if not listed:
            result.error("design/UI.md", "no lista pantallas con su módulo (`Screens/<Nombre>.luau`)")

    if not ui_dir.is_dir():
        result.error("src/client/UI", "no existe")
        return result
    if not (ui_dir / "init.client.luau").exists():
        result.error("src/client/UI/init.client.luau", "falta la entrada de la interfaz")

    kit = ui_dir / "Kit"
    if not kit.is_dir():
        result.error("src/client/UI/Kit", "falta el kit; cópialo de assets/templates de roblox-ui-designer")
    else:
        for name, api in KIT_API.items():
            path = kit / name
            if not path.exists():
                result.error(f"src/client/UI/Kit/{name}", "falta")
                continue
            code = strip_comments(path.read_text(encoding="utf-8"))
            module = name.removesuffix(".luau")
            missing = [f for f in api if not re.search(rf"\bfunction\s+{module}\.{f}\s*\(", code)]
            if missing:
                result.error(f"src/client/UI/Kit/{name}", f"faltan funciones del kit: {', '.join(missing)}")
            absent = [f for f in KIT_API_RECOMMENDED.get(name, []) if not re.search(rf"\bfunction\s+{module}\.{f}\s*\(", code)]
            if absent:
                result.warn(
                    f"src/client/UI/Kit/{name}",
                    f"el kit no tiene modo compacto ({', '.join(absent)}): en un celular en horizontal el HUD se pisa con el chat y los controles; copia el kit de la plantilla",
                )
            if name == "Components.luau":
                modal = re.search(r"function\s+Components\.modal\s*\(.*?\nend\n", code, flags=re.DOTALL)
                if modal and "ScrollingFrame" not in modal.group(0):
                    result.warn(
                        f"src/client/UI/Kit/{name}",
                        "Kit.modal no desplaza su contenido: en un celular en horizontal el botón de cerrar queda fuera de la pantalla",
                    )
            template = KIT_TEMPLATE / name
            if template.exists() and normalize(template.read_text(encoding="utf-8")) != normalize(path.read_text(encoding="utf-8")):
                result.warn(f"src/client/UI/Kit/{name}", "difiere de la plantilla del kit; los cambios del juego van en Screens")

    if kit.is_dir():
        for name in KIT_RECOMMENDED_FILES:
            path = kit / name
            if not path.exists():
                result.warn(f"src/client/UI/Kit/{name}", "falta: el kit no puede traducir texto; copia el kit de la plantilla")
                continue
            template = KIT_TEMPLATE / name
            if template.exists() and normalize(template.read_text(encoding="utf-8")) != normalize(path.read_text(encoding="utf-8")):
                result.warn(f"src/client/UI/Kit/{name}", "difiere de la plantilla del kit; los cambios del juego van en Screens")

    theme_path = game / "src" / "shared" / "Theme.json"
    if not theme_path.exists():
        result.error("src/shared/Theme.json", "el kit necesita el tema; pídelo al art director (roblox-art-director)")
    else:
        try:
            theme = json.loads(theme_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            result.error("src/shared/Theme.json", f"JSON inválido: {exc}")
            theme = {}
        if not isinstance(theme, dict):
            theme = {}
        fonts = theme.get("fonts") if isinstance(theme.get("fonts"), dict) else {}
        metrics = theme.get("ui") if isinstance(theme.get("ui"), dict) else {}
        missing_fonts = [k for k in KIT_FONTS if k not in fonts]
        missing_metrics = [k for k in KIT_METRICS if k not in metrics]
        if missing_fonts:
            result.error("src/shared/Theme.json", f"faltan fuentes que usa el kit: {', '.join(missing_fonts)}")
        if missing_metrics:
            result.error("src/shared/Theme.json", f"faltan métricas de UI que usa el kit: {', '.join(missing_metrics)}")

    screens_dir = ui_dir / "Screens"
    screens = {p.stem: p for p in screens_dir.glob("*.luau")} if screens_dir.is_dir() else {}
    for name in sorted(listed - set(screens)):
        result.error("design/UI.md", f"la pantalla Screens/{name}.luau no existe")
    for name in sorted(set(screens) - listed):
        result.warn(f"src/client/UI/Screens/{name}.luau", "no aparece en design/UI.md")

    client_files = [p for p in (game / "src" / "client").rglob("*.luau") if kit not in p.parents]
    read_attributes: dict[str, str] = {}
    used_texts: dict[str, str] = {}
    for path in client_files:
        where = path.relative_to(game).as_posix()
        code = strip_comments(path.read_text(encoding="utf-8"))
        for _kind, first, second, marked in TEXT_CALL.findall(code):
            for found_text in (first, second, marked):
                if found_text:
                    used_texts.setdefault(unescape(found_text), where)
        for names in TABS_CALL.findall(code):
            for tab_name in re.findall(r"\"((?:[^\"\\\n]|\\.)*)\"", names):
                used_texts.setdefault(unescape(tab_name), where)
        if path.parent == screens_dir:
            bare = [m for pattern in BARE_TEXT for m in pattern.findall(code) if len(re.findall(r"[A-Za-z]", m)) >= 2]
            if bare:
                result.warn(where, f"{len(bare)} texto(s) fijo(s) sin Kit.t (por ejemplo {bare[0][:40]!r}): todo texto del jugador se pide con Kit.t(\"English text\") para poder traducirlo")
        # Los mensajes de depuración (warn, print) son del programador, no del jugador.
        player_code = re.sub(r"^[ \t]*(?:warn|print)\(.*$", "", code, flags=re.MULTILINE)
        foreign = [lit for lit in STRING_LITERAL.findall(player_code) if NON_ENGLISH.search(lit)]
        if foreign:
            result.warn(
                where,
                f"{len(foreign)} texto(s) fijo(s) con letras que el inglés no usa (por ejemplo {foreign[0][:40]}): el idioma base es inglés; escríbelos en Strings.csv y usa Kit.t",
            )
        if re.search(r"Instance\.new\(\s*[\"']ScreenGui[\"']", code):
            result.warn(where, "crea un ScreenGui propio; usa Kit.layer o Kit.slot para respetar las zonas seguras")
        if re.search(r"Instance\.new\(\s*[\"'](?:TextButton|ImageButton)[\"']", code):
            result.warn(where, "crea botones sueltos; usa Kit.button para el tamaño táctil, el tema y el gamepad")
        if path.parent == screens_dir and not ROOT_PLACEMENT.search(code):
            result.warn(where, "la pantalla no coloca nada con Kit.slot, Kit.modal, Kit.toast ni Kit.layer")
        for attribute in re.findall(r":GetAttribute\(\s*[\"'](\w+)[\"']\s*\)", code):
            read_attributes.setdefault(attribute, where)
        for attribute in re.findall(r"bindAttribute\(\s*[^,]+,\s*[\"'](\w+)[\"']", code):
            read_attributes.setdefault(attribute, where)
        for attribute in re.findall(r"for\s+_,\s*\w+\s+in\s+\{([^}]*)\}\s+do\s+Kit\.bindAttribute", code):
            for name in re.findall(r"[\"'](\w+)[\"']", attribute):
                read_attributes.setdefault(name, where)

    server_code = "\n".join(strip_comments(p.read_text(encoding="utf-8")) for p in (game / "src").rglob("*.luau")
                            if "client" not in p.relative_to(game / "src").parts[:1])
    for attribute, where in sorted(read_attributes.items()):
        if not re.search(rf"SetAttribute\(\s*[\"']{attribute}[\"']", server_code):
            result.warn(where, f"la UI lee el atributo {attribute!r}, pero ningún script del servidor lo escribe")

    # El kit y los datos (Catalog, Config) también llevan textos: se leen para saber qué filas se usan.
    for path in (game / "src").rglob("*.luau"):
        raw_code = path.read_text(encoding="utf-8")
        for literal in MARKED_TEXT.findall(raw_code):
            used_texts.setdefault(unescape(literal[1:-1]), path.relative_to(game).as_posix())
        if path in client_files:
            continue
        if path.relative_to(game / "src").parts[0] != "client":
            bare_world = []
            for rhs in WORLD_TEXT_ASSIGN.findall(strip_comments(raw_code)):
                rhs = MARK_CALL.sub("", rhs)
                bare_world += [lit for lit in STRING_LITERAL.findall(rhs) if re.search(r"[A-Za-z]{2}", lit)]
            if bare_world:
                result.warn(
                    path.relative_to(game).as_posix(),
                    f"{len(bare_world)} texto(s) del mundo sin Text.mark (por ejemplo {bare_world[0][:40]}): lo que el servidor pone en carteles y avisos se escribe en inglés con Text.mark(\"...\") para que cada cliente lo traduzca",
                )
        for _kind, first, second, marked in TEXT_CALL.findall(strip_comments(raw_code)):
            for found_text in (first, second, marked):
                if found_text:
                    used_texts.setdefault(unescape(found_text), path.relative_to(game).as_posix())
    check_strings(game, used_texts, result)

    gdd = game / "GDD.md"
    if gdd.exists() and "Estado para la UI" not in gdd.read_text(encoding="utf-8"):
        result.warn("GDD.md", "falta la sección \"Estado para la UI\" en la Arquitectura (contrato del builder con la UI)")
    return result


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Revisa la interfaz de un juego de la fábrica.")
    parser.add_argument("game", type=Path, help="carpeta del juego (la que contiene GDD.md)")
    parser.add_argument("--json", action="store_true", help="imprime el resultado como JSON")
    args = parser.parse_args(argv)
    if not args.game.is_dir():
        print(f"ERROR no existe la carpeta {args.game}")
        return 2
    result = check_game(args.game.resolve())
    if args.json:
        print(json.dumps({"errors": result.errors, "warnings": result.warnings}, ensure_ascii=False, indent=2))
    else:
        print(f"Revisión de UI: {args.game}")
        for line in result.errors:
            print(f"ERROR {line}")
        for line in result.warnings:
            print(f"WARN  {line}")
        print(f"Resultado: {len(result.errors)} errores, {len(result.warnings)} advertencias")
    return 1 if result.errors else 0


if __name__ == "__main__":
    sys.exit(main())
