#!/usr/bin/env python3
"""Mantiene src/shared/Strings.csv al día leyendo el código: nadie escribe identificadores.

El texto en inglés es la clave: el código dice Kit.t("Buy") y el CSV tiene "Buy" en la columna
Source con su traducción al lado. Este script encuentra los textos del código y agrega al CSV
las filas que falten, sin tocar las traducciones que ya existen.

Uso:
    python sync_strings.py <carpeta-del-juego>                     # agrega las filas que faltan
    python sync_strings.py <carpeta-del-juego> --locales es pt-br  # además crea esas columnas
    python sync_strings.py <carpeta-del-juego> --check             # no escribe; sale con 1 si falta algo
    python sync_strings.py <carpeta-del-juego> --prune             # quita las filas que el código ya no usa
    python sync_strings.py <carpeta-del-juego> --pending es        # imprime en JSON lo que falta traducir a es
    python sync_strings.py <carpeta-del-juego> --apply es.json --locale es   # escribe las traducciones

Textos que encuentra (solo literales entre comillas):
    Kit.t("texto")  Localize.t("texto")  Kit.tn("uno", "otros", n)  Text.mark("texto")
    Kit.tabs(padre, { "Tab A", "Tab B" })      (los nombres de las pestañas)
    "texto", -- @text      (para un dato que debe seguir siendo un literal, como un valor de Config)
Los que se piden con una variable (Kit.t(item.name)) no se ven: el dato lleva Text.mark o @text.

Traducir lo que falta no lo hace este script: el texto en inglés queda en la columna Source y las
columnas de idioma en blanco (el juego muestra inglés mientras tanto). Rellénalas a mano, con un
traductor, o pídele a Claude: --pending saca la lista y --apply la vuelve a meter.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from pathlib import Path

STRINGS = Path("src") / "shared" / "Strings.csv"
CORE = ["Key", "Source", "Context", "Example"]
CORE_LOWER = {c.lower() for c in CORE} | {"options", "start", "location"}
CALL = re.compile(r"(?<!function )\b(?:Kit|Localize)\.(t|tn)\(|(?<!function )\bText\.mark\(")
LITERAL = re.compile(r"""\s*(?:"((?:[^"\\\n]|\\.)*)"|'((?:[^'\\\n]|\\.)*)')""")
# Un literal seguido de "-- @text": dato de texto que no puede llamar funciones (Config, LiveOps).
MARKED = re.compile(r"""("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')\s*,?[ \t]*--[ \t]*@text\b""")
TABS = re.compile(r"\bKit\.tabs\(\s*[^,{}]+,\s*\{([^}]*)\}")
ESCAPES = {"n": "\n", "t": "\t", '"': '"', "'": "'", "\\": "\\"}


def strip_comments(code: str) -> str:
    code = re.sub(r"--\[(=*)\[.*?\]\1\]", lambda m: "\n" * m.group(0).count("\n"), code, flags=re.DOTALL)
    return re.sub(r"--[^\n]*", "", code)


def unescape(raw: str) -> str:
    return re.sub(r"\\(.)", lambda m: ESCAPES.get(m.group(1), m.group(1)), raw)


def literal_at(code: str, pos: int) -> tuple[str | None, int]:
    """Literal que empieza en pos (tras espacios): (texto, posición siguiente) o (None, pos)."""
    match = LITERAL.match(code, pos)
    if not match:
        return None, pos
    raw = match.group(1) if match.group(1) is not None else match.group(2)
    return unescape(raw), match.end()


def scan(game: Path) -> tuple[dict[str, str], list[str]]:
    """Textos del código -> archivo donde aparecen primero; y llamadas que no se pudieron leer."""
    found: dict[str, str] = {}
    dynamic: list[str] = []
    for path in sorted((game / "src").rglob("*.luau")):
        if path.parent.name == "Kit" and path.parent.parent.name == "UI":
            continue  # el kit tiene sus propios textos fijos en inglés; se leen abajo
        raw = path.read_text(encoding="utf-8")
        collect(strip_comments(raw), path.relative_to(game).as_posix(), path.stem, found, dynamic)
        for marked in MARKED.findall(raw):
            found.setdefault(unescape(marked[1:-1]), path.stem)
    for name in ("Layout", "Components", "Input"):
        kit_file = game / "src" / "client" / "UI" / "Kit" / f"{name}.luau"
        if kit_file.exists():
            code = strip_comments(kit_file.read_text(encoding="utf-8"))
            collect(code, kit_file.relative_to(game).as_posix(), f"Kit {name}", found, dynamic)
    return found, dynamic


def collect(code: str, where: str, label: str, found: dict[str, str], dynamic: list[str]) -> None:
    for tabs in TABS.finditer(code):
        for name in re.findall(r"\"((?:[^\"\\\n]|\\.)*)\"", tabs.group(1)):
            found.setdefault(unescape(name), label)
    for call in CALL.finditer(code):
        kind = call.group(1)
        text, end = literal_at(code, call.end())
        line = code.count("\n", 0, call.start()) + 1
        if text is None:
            dynamic.append(f"{where}:{line}")
            continue
        found.setdefault(text, label)
        if kind == "tn":
            comma = re.compile(r"\s*,").match(code, end)
            second, _ = literal_at(code, comma.end()) if comma else (None, end)
            if second is None:
                dynamic.append(f"{where}:{line}")
            else:
                found.setdefault(second, label)


class Table:
    """Strings.csv en memoria: cabecera, filas como listas y acceso por nombre de columna."""

    def __init__(self, rows: list[list[str]]):
        self.header = rows[0] if rows else list(CORE)
        self.rows = [r + [""] * (len(self.header) - len(r)) for r in rows[1:] if any(c.strip() for c in r)]

    def col(self, name: str) -> int | None:
        for i, h in enumerate(self.header):
            if h.strip().lower() == name.lower():
                return i
        return None

    def ensure(self, name: str) -> int:
        existing = self.col(name)
        if existing is not None:
            return existing
        self.header.append(name)
        for row in self.rows:
            row.append("")
        return len(self.header) - 1

    def locales(self) -> list[str]:
        return [h for h in self.header if h.strip() and h.strip().lower() not in CORE_LOWER]

    def dump(self) -> str:
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(self.header)
        writer.writerows(self.rows)
        return out.getvalue()


def load(game: Path) -> Table:
    path = game / STRINGS
    if not path.exists():
        return Table([list(CORE)])
    return Table(list(csv.reader(io.StringIO(path.read_text(encoding="utf-8-sig")))))


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Sincroniza Strings.csv con los textos del código.")
    parser.add_argument("game", type=Path)
    parser.add_argument("--locales", nargs="*", default=[], help="idiomas cuyas columnas se crean (es, pt-br...)")
    parser.add_argument("--check", action="store_true", help="no escribe: sale con 1 si faltan filas")
    parser.add_argument("--prune", action="store_true", help="quita las filas sin Key que el código ya no usa")
    parser.add_argument("--pending", metavar="LOCALE", help="imprime en JSON los textos sin traducir a ese idioma")
    parser.add_argument("--apply", metavar="JSON", type=Path, help="archivo JSON {texto: traducción} para escribir")
    parser.add_argument("--locale", metavar="LOCALE", help="idioma de --apply")
    args = parser.parse_args(argv)
    game = args.game.resolve()
    if not (game / "src").is_dir():
        print(f"ERROR no existe {game / 'src'}")
        return 2

    table = load(game)
    source_at, key_at, context_at = table.ensure("Source"), table.ensure("Key"), table.ensure("Context")
    table.ensure("Example")
    for locale in args.locales:
        table.ensure(locale)

    found, dynamic = scan(game)
    known = {row[source_at]: row for row in table.rows}
    explicit_keys = {row[key_at] for row in table.rows if row[key_at]}

    if args.apply:
        if not args.locale:
            print("ERROR --apply necesita --locale")
            return 2
        data = json.loads(args.apply.read_text(encoding="utf-8"))
        index = table.ensure(args.locale)
        applied = missing = 0
        for text, translation in data.items():
            row = known.get(text)
            if row is None:
                missing += 1
                continue
            row[index] = translation
            applied += 1
        (game / STRINGS).write_text(table.dump(), encoding="utf-8", newline="")
        print(f"{applied} traducciones escritas en [{args.locale}]; {missing} textos que no están en Strings.csv")
        return 0

    new = [text for text in found if text not in known and text not in explicit_keys]
    orphans = [text for text, row in known.items() if text not in found and not row[key_at]]
    if args.pending:
        index = table.ensure(args.pending)
        pending = {row[source_at]: "" for row in table.rows if not row[index].strip()}
        for text in new:
            pending[text] = ""
        print(json.dumps(pending, ensure_ascii=False, indent=2))
        return 0

    if args.check:
        for text in new:
            print(f"FALTA   {text!r} (en {found[text]})")
        for text in orphans:
            print(f"SOBRA   {text!r}")
        print(f"{len(new)} textos sin fila, {len(orphans)} filas sin uso")
        return 1 if new else 0

    for text in new:
        row = [""] * len(table.header)
        row[source_at] = text
        row[context_at] = found[text]
        table.rows.append(row)
    removed = 0
    if args.prune and orphans:
        keep = [r for r in table.rows if r[key_at] or r[source_at] in found]
        removed = len(table.rows) - len(keep)
        table.rows = keep
    (game / STRINGS).parent.mkdir(parents=True, exist_ok=True)
    (game / STRINGS).write_text(table.dump(), encoding="utf-8", newline="")

    print(f"Strings.csv: {len(new)} filas nuevas, {removed} quitadas, {len(table.rows)} en total")
    if orphans and not args.prune:
        print(f"  {len(orphans)} filas sin uso en el código (--prune las quita): {', '.join(repr(o) for o in orphans[:3])}{'...' if len(orphans) > 3 else ''}")
    for locale in table.locales():
        index = table.col(locale)
        empty = sum(1 for r in table.rows if index is not None and not r[index].strip())
        if empty:
            print(f"  [{locale}] {empty} de {len(table.rows)} sin traducir: python sync_strings.py {args.game} --pending {locale}")
    if dynamic:
        print(f"  {len(dynamic)} llamada(s) con texto no literal, que no se pueden leer (el dato lleva Text.mark): {', '.join(dynamic[:3])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
