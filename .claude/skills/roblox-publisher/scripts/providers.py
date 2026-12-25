#!/usr/bin/env python3
"""Generadores de imágenes por prompt: APIs (Cloudflare, Pollinations) y navegador (Gemini, Copilot).

Portados de las herramientas de arte de «Ecos del Umbral» (image_bot.py y api_services.py).

    python providers.py list                      # qué se puede usar en esta máquina
    python providers.py login gemini              # una vez por servicio: abre el navegador para iniciar sesión

Cloudflare necesita CF_ACCOUNT_ID y CF_API_TOKEN (token con permiso "Workers AI").
Los servicios de navegador necesitan `pip install playwright` y la sesión iniciada. El perfil del
navegador (cookies de la sesión) vive fuera del juego: ROBLOX_FACTORY_PROFILES o ~/.roblox-factory/profiles.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UA = {"User-Agent": "roblox-factory-publisher"}
TIMEOUT = 240
BROWSERS = {
    "gemini": {"channel": "chrome", "url": "https://gemini.google.com/app", "headless": True,
               "input": ["div.ql-editor[contenteditable=true]", "[role=textbox]"]},
    # Copilot (modelo de imágenes de OpenAI) pierde la sesión sin ventana.
    "copilot": {"channel": "msedge", "url": "https://copilot.microsoft.com/", "headless": False,
                "input": ["textarea", "[role=textbox]"]},
}
APIS = ("cloudflare", "cloudflare-hd", "pollinations")
NAMES = (*APIS, *BROWSERS)
MIN_IMAGE = 400     # ignora avatares e iconos de la página
STABLE_SECS = 6     # sin cambios durante este tiempo: la respuesta terminó


def profiles_dir() -> Path:
    return Path(os.environ.get("ROBLOX_FACTORY_PROFILES") or Path.home() / ".roblox-factory" / "profiles")


def extension(data: bytes) -> str:
    return ".png" if data[:4] == b"\x89PNG" else ".jpg"


def cloudflare_ready() -> bool:
    return bool(os.environ.get("CF_ACCOUNT_ID") and os.environ.get("CF_API_TOKEN"))


def default_provider(width: int, height: int) -> str:
    """Cuadradas: FLUX schnell (casi gratis). Otras proporciones: un modelo que acepta ancho y alto."""
    if not cloudflare_ready():
        return "pollinations"
    return "cloudflare" if width == height else "cloudflare-hd"


# ------------------------------------------------------------------ APIs

def _cloudflare(model: str, body: dict) -> bytes:
    if not cloudflare_ready():
        raise RuntimeError("faltan las variables de entorno CF_ACCOUNT_ID y CF_API_TOKEN")
    url = f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}/ai/run/{model}"
    request = urllib.request.Request(url, json.dumps(body).encode(), {
        **UA, "Authorization": f"Bearer {os.environ['CF_API_TOKEN']}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            result = json.load(response)
    except urllib.error.HTTPError as exc:  # el motivo (filtro de contenido, cuota) viene en el cuerpo
        raise RuntimeError(f"Cloudflare {exc.code}: {exc.read()[:300].decode(errors='replace')}") from None
    if not result.get("success"):
        raise RuntimeError(f"Cloudflare: {result.get('errors')}")
    return base64.b64decode(result["result"]["image"])


def api_generate(provider: str, prompt: str, width: int, height: int) -> bytes:
    if provider == "cloudflare":  # solo cuadradas: no acepta ancho ni alto
        return _cloudflare("@cf/black-forest-labs/flux-1-schnell", {"prompt": prompt[:2048], "steps": 8})
    if provider == "cloudflare-hd":  # unas 100 veces más cara en neurons que la anterior
        return _cloudflare("@cf/leonardo/lucid-origin",
                           {"prompt": prompt, "width": width, "height": height, "num_steps": 25})
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt, safe="")
           + f"?model=flux&width={width}&height={height}&nologo=true&enhance=false&private=true")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=TIMEOUT) as response:
        data = response.read()
    if data[:3] not in (b"\xff\xd8\xff", b"\x89PN"):
        raise RuntimeError(f"Pollinations no devolvió una imagen: {data[:120]!r}")
    return data


# ------------------------------------------------------------------ navegador

class Browsers:
    """Un navegador por servicio, abierto la primera vez que se usa."""

    def __init__(self, show: bool = False):
        self.show = show
        self.playwright = None
        self.contexts: dict = {}

    def page(self, name: str, visible: bool = False):
        if name in self.contexts:
            return self.contexts[name]
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise RuntimeError("falta Playwright: pip install playwright && playwright install") from None
        if self.playwright is None:
            self.playwright = sync_playwright().start()
        service = BROWSERS[name]
        profile = profiles_dir() / name
        profile.mkdir(parents=True, exist_ok=True)
        context = self.playwright.chromium.launch_persistent_context(
            str(profile), channel=service["channel"], headless=service["headless"] and not (visible or self.show),
            viewport={"width": 1280, "height": 900}, args=["--disable-blink-features=AutomationControlled"])
        page = context.pages[0] if context.pages else context.new_page()
        self.contexts[name] = (context, page)
        return context, page

    def close(self):
        for context, _ in self.contexts.values():
            context.close()
        self.contexts = {}
        if self.playwright:
            self.playwright.stop()
            self.playwright = None


def _find_input(page, selectors):
    deadline = time.time() + 30
    while time.time() < deadline:
        for selector in selectors:
            locator = page.locator(selector).first
            if locator.count() and locator.is_visible():
                return locator
        time.sleep(0.5)
    raise RuntimeError("no encontré la caja de texto (¿falta iniciar sesión o cambió la página?)")


def _attach(page, path: Path):
    """Adjunta una imagen de referencia (input de archivo oculto o el menú de cargas)."""
    hidden = page.locator("input[type=file]")
    if hidden.count():
        hidden.first.set_input_files(str(path))
    else:
        page.locator("button[aria-label*='Cargas y herramientas'], button[aria-label*='Upload'], "
                     "button[aria-label*='ubir']").first.click()
        time.sleep(1)
        with page.expect_file_chooser(timeout=10000) as chooser:
            page.get_by_text(re.compile(r"Subir (archivos|fotos)|Upload (files|photos)", re.I)).first.click()
        chooser.value.set_files(str(path))
    time.sleep(4)


def _download(context, page, name: str, source: str) -> bytes:
    if source.startswith("data:"):
        return base64.b64decode(source.split(",", 1)[1])
    if source.startswith("blob:"):
        # La página puede no dejar releer el blob con fetch; la imagen ya mostrada sí se puede copiar a un canvas.
        encoded = page.evaluate(
            """async (u) => {
                 try { const b = await (await fetch(u)).blob();
                   return await new Promise(r => { const f = new FileReader();
                     f.onload = () => r(f.result.split(',')[1]); f.readAsDataURL(b); });
                 } catch (error) {
                   const i = [...document.images].find(i => (i.currentSrc || i.src) === u);
                   if (!i) throw error;
                   const c = document.createElement('canvas');
                   c.width = i.naturalWidth; c.height = i.naturalHeight;
                   c.getContext('2d').drawImage(i, 0, 0);
                   return c.toDataURL('image/png').split(',')[1];
                 }
               }""", source)
        return base64.b64decode(encoded)
    full = re.sub(r"=[sw]\d+.*$", "=s0", source) if name == "gemini" and "googleusercontent" in source else source
    response = context.request.get(full)
    if not response.ok:
        response = context.request.get(source)
    return response.body()


def browser_generate(browsers: Browsers, name: str, prompt: str, reference: Path | None = None) -> list[bytes]:
    context, page = browsers.page(name)
    service = BROWSERS[name]
    page.goto(service["url"], wait_until="domcontentloaded")
    box = _find_input(page, service["input"])
    time.sleep(2)
    if reference:
        _attach(page, reference)
    big = (f"() => [...document.images].filter(i => i.naturalWidth >= {MIN_IMAGE} && i.naturalHeight >= {MIN_IMAGE})"
           ".map(i => i.currentSrc || i.src)")
    before = set(page.evaluate(big))
    box.click()
    box.fill("Generate an image. " + prompt)  # todo lo que va al generador, en inglés
    page.keyboard.press("Enter")
    start, changed, last = time.time(), time.time(), set()
    while time.time() - start < TIMEOUT:
        time.sleep(1)
        new = set(page.evaluate(big)) - before
        if reference:  # la miniatura del adjunto es blob:, no un resultado
            new = {source for source in new if not source.startswith("blob:")}
        if new != last:
            last, changed = new, time.time()
        if new and time.time() - changed >= STABLE_SECS:
            break
    if not last:
        shot = Path(tempfile.gettempdir()) / f"roblox-publisher-{name}.png"
        # Sin los 300 px de la izquierda: la barra lateral muestra el historial de la cuenta.
        page.screenshot(path=str(shot), clip={"x": 300, "y": 0, "width": 980, "height": 900})
        raise RuntimeError(f"no devolvió imágenes (sesión vencida, demora o prompt rechazado); mira {shot}")
    return [_download(context, page, name, source) for source in sorted(last)]


def generate(browsers: Browsers, provider: str, prompt: str, width: int, height: int,
             reference: Path | None = None) -> list[bytes]:
    if provider in BROWSERS:
        shape = "Square 1:1" if width == height else "Wide 16:9 landscape"
        return browser_generate(browsers, provider, f"{prompt} {shape} image.", reference)
    if provider not in APIS:
        raise RuntimeError(f"proveedor desconocido: {provider} (hay: {', '.join(NAMES)})")
    return [api_generate(provider, prompt, width, height)]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    sub.add_parser("login").add_argument("service", choices=BROWSERS)
    args = parser.parse_args()
    if args.command == "list":
        print(f"cloudflare, cloudflare-hd: {'listos' if cloudflare_ready() else 'faltan CF_ACCOUNT_ID y CF_API_TOKEN'}")
        print("pollinations: sin cuenta; pone marca de agua, solo para borradores")
        for name in BROWSERS:
            used = (profiles_dir() / name).exists()
            print(f"{name}: {'hay un perfil' if used else 'sin sesión: python providers.py login ' + name}")
        return 0
    browsers = Browsers()
    try:
        _, page = browsers.page(args.service, visible=True)
        page.goto(BROWSERS[args.service]["url"])
        input(f"Inicia sesión en {args.service} en la ventana y presiona Enter aquí...")
    finally:
        browsers.close()
    print(f"Sesión guardada en {profiles_dir() / args.service}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
