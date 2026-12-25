---
name: roblox-publisher
description: Preparar y subir la ficha de tienda de un juego de Roblox. Escribe el nombre y la descripción, arma los prompts de todas las imágenes que hacen falta (icono, miniaturas, imagen de cada Game Pass y Developer Product), las genera con IA (Cloudflare, Gemini, Copilot), las recorta a la medida de Roblox, prepara la prueba A/B de miniaturas y, con el visto bueno del usuario, las sube con Open Cloud y crea los pases y productos. Úsalo siempre que el usuario pida la descripción del juego, el texto o las imágenes para publicar, un icono, una miniatura o thumbnail, una prueba A/B de la portada, imágenes para lo que se vende en la tienda, o quiera subir todo eso a Roblox. No decide qué se vende ni el beneficio (roblox-game-designer y los módulos de monetización), no escribe el flujo de compra (roblox-game-builder) ni publica los places.
metadata:
  version: "1.1.1"
  last_verified: "2026-12-08"
---

# Roblox Publisher

Del juego terminado a la ficha de tienda subida: textos, imágenes y ofertas. Todo sale de un manifest, `store/store.json`, así que se puede repetir sin volver a generar ni a subir lo que no cambió.

Medidas, proveedores, endpoints y permisos: [referencia](references/publishing.md).

## Recorrido

Cuando el usuario pide "la descripción para publicar", "las imágenes del juego" o algo así, haz los pasos 1 a 4 sin esperar más instrucciones y detente en el 5 para pedir el visto bueno.

### 1. Leer el juego

Del `GDD.md` (concepto, loop, público, idiomas, "Monetización seleccionada"), `src/shared/Theme.json` o `design/ART.md` (paleta y estilo), `src/shared/Places.json` (el `placeId` del place inicial) y el contenido real: zonas, vehículos, armas, personajes. Sin GDD, pregunta qué es el juego y qué se vende.

Solo promete lo que el juego tiene hoy. Una descripción o una miniatura con contenido que no existe confunde al jugador.

### 2. Escribir `store/store.json`

```json
{
  "schemaVersion": 1,
  "universeId": 0,
  "placeId": 0,
  "listing": {"name": "Neon Syndicate", "description": "English text, up to 1000 characters.",
              "translations": {"es": {"description": "Texto en español."}}},
  "style": "Stylized 3D toy-like game art, blocky low-poly shapes, deep navy shadows with cyan and magenta neon light",
  "avoid": "No text, no letters, no numbers, no logos, no watermark, no UI, no real car brands, no license plates",
  "images": [
    {"id": "icon", "kind": "icon", "title": "NEON\nSYNDICATE", "prompt": "..."},
    {"id": "thumb_city", "kind": "thumbnail", "alt": "Night chase downtown", "prompt": "..."},
    {"id": "diamonds_small", "kind": "product", "name": "80 Diamonds", "description": "Get 80 diamonds.", "price": null, "prompt": "..."},
    {"id": "vip_underboss", "kind": "pass", "name": "VIP Underboss", "description": "Gold phone theme and more Stash.", "price": null, "prompt": "..."}
  ]
}
```

- **Un icono, de 3 a 5 miniaturas** (entre 1 y 10) y **una imagen por cada oferta del GDD**, con `id` igual a su `key`. `store.py check` falla si falta alguna.
- **Textos en el idioma base del juego** (inglés en la fábrica). Las traducciones van en `translations` y el usuario las pega en Creator Hub.
- **`price` lo decide el usuario.** Propón valores si pide ayuda, pero escribe `null` hasta que confirme: sin precio, la oferta se crea fuera de venta.
- La `description` de cada oferta dice exactamente qué recibe el comprador, igual que el GDD.

**Prompts.** Todo lo que lee un generador va en inglés (`style`, `avoid`, `prompt`, `title`, `alt` y `angle`), aunque la conversación sea en otro idioma:

- `style` es común a todas: así la ficha parece de un solo juego. Dice solo **cómo** se ve (render, formas, colores del tema), nunca **qué** hay: si nombra autos o una ciudad, aparecen también en el icono de un pack de monedas. Formas de bloques y estilizadas: un render fotorrealista promete otro juego.
- **Personajes: nombra el avatar de Roblox.** Sin la palabra, o con «blocky toy figure», salen muñecos de LEGO o Playmobil. Lo que funcionó con Gemini: `3D rendered Roblox game thumbnail made in Blender. Every character is a Roblox R15 avatar: tall proportions about five heads high, matte blocky torso, blocky arms and legs, simple block hands without separate fingers, a rounded head with a flat 2D face decal, big 3D hair accessories and layered streetwear clothing. Not a toy minifigure. No Roblox logo`.
- Si dices «Roblox», termina con `No Roblox logo` (`check` avisa si falta) y revisa que no lo haya pintado. FLUX y Lucid ignoran los «no»: con ellos el logo puede salir igual.
- **Autos:** los generadores copian superdeportivos reales aunque pidas que no haya marcas. Describe uno inventado: `invented game car, chunky boxy body, flat angled panels, simple square headlights, plain hood without any badge or emblem`.
- Cada `prompt` describe una sola escena: sujeto, acción, encuadre, luz. Icono: un sujeto grande y centrado que se entienda a 150 px. Miniaturas: cada una muestra una parte distinta del juego (una zona, un modo). Ofertas: un objeto centrado sobre fondo simple, sin nada importante en las esquinas (se recortan en círculo); los packs de una misma moneda crecen a la vista del chico al grande.
- Nunca nombres otros juegos, marcas, modelos de auto ni personas.
- Los modelos FLUX y Lucid hacen poco caso a "no …": describe lo que sí quieres ("fictional boxy cars") y deja `avoid` como refuerzo.
- No pidas letras: salen mal escritas. El texto va en `title`, que `finalize` pinta encima. Úsalo en el icono y en una miniatura; en las ofertas, casi nunca. Sin precios ni cantidades de Robux en las imágenes.
- Para que se parezca a **tu** juego, guarda una captura de Studio en `store/refs/` y ponla en `"reference"`: la usan Gemini y Copilot.

**Referencias del usuario.** Si trae portadas o arte de otro juego, toma el lenguaje (técnica, paleta, hora del día, encuadre, energía) y escríbelo con palabras. No copies personajes, logos, tipografías ni la composición reconocible de su portada, no pongas esas imágenes en `reference` (el resultado sale calcado) y díselo al usuario antes de generar: Roblox retira juegos que imitan marcas ajenas. `reference` es para capturas del propio juego. Una portada con estilo propio distinto del resto usa `"style"` dentro de esa imagen.

**Prueba A/B de portada.** Pon `"home": true` en 2 a 5 miniaturas. Cada una prueba una idea distinta (personajes, persecución, progreso, atraco), no cinco versiones de la misma: así el resultado enseña algo. Anota la idea en `"angle"`, y que todas compartan título y estilo para que la diferencia sea la idea. Roblox reparte las vistas, muestra más la que mejor convierte y deja los resultados solo en Creator Hub (*Thumbnails → Home Page → Thumbnail Performance*); no hay API para leerlos, así que pide al usuario esa tabla antes de cambiar la ganadora. Necesita tráfico de portada: en un juego privado o de prueba no habrá datos.

Título: `"title"`, `"titleColors": ["#22E4F0", "#FF4FB6"]` (degradado) y `"titlePosition": "top"` si abajo tapa algo.

### 3. Generar y elegir

```bash
python <skill-dir>/scripts/providers.py list           # qué proveedores hay en esta máquina
python <skill-dir>/scripts/store.py generate <Juego>
python <skill-dir>/scripts/store.py sheet <Juego> --raw
```

**Mira las imágenes** (la hoja `store/candidates.png` y, para las finalistas, cada archivo) antes de elegir. Descarta las que tengan letras inventadas, marcas o autos reconocibles, manos o ruedas deformes, o un estilo que no se parece al juego. Para rehacer una: cambia su `prompt` (se genera sola) o usa `--again --only <id>`. Con varias candidatas, anota la elegida en `"pick"`.

Sin `--provider`, las cuadradas salen con `cloudflare` (casi gratis) y las miniaturas con `cloudflare-hd` (16:9 de verdad, consume mucha más cuota: genera las que hacen falta, sin repetir por probar). `gemini` o `copilot` suelen dar mejores finales y admiten referencia; si no hay sesión, pídele al usuario que corra `providers.py login <servicio>`.

Si ningún proveedor responde (cuota agotada, página que no genera), no insistas: `store.py prompts <Juego>` escribe `store/PROMPTS.md` para que el usuario los pegue en el generador que quiera (Gemini, ChatGPT) y guarde cada imagen en `store/raw/<id>/`. Desde ahí sigue igual.

### 4. Terminar y revisar

```bash
python <skill-dir>/scripts/store.py finalize <Juego>   # medida exacta, título y store/sheet.png
python <skill-dir>/scripts/store.py check <Juego>
python <skill-dir>/scripts/publish.py <Juego>          # plan, sin cambiar nada
```

Mira `store/sheet.png`: título legible, nada importante fuera del círculo, icono claro en chico.

### 5. Visto bueno y subida

Lo subido **no se puede borrar** (imágenes, pases, productos) y los precios quedan a la venta. Muestra al usuario la hoja, el nombre, la descripción, la tabla de ofertas con precios y el plan, y espera un sí sobre eso. Un pedido anterior de "subí todo" no reemplaza este paso: todavía no había visto las imágenes.

Con el juego ya publicado, corre antes `publish.py <Juego> --remote`: muestra lo que hay hoy (las miniaturas se reemplazan todas juntas).

```bash
python <skill-dir>/scripts/publish.py <Juego> --apply
```

Si falta un permiso, pide al usuario que lo active; no busques otra vía. Si algo falla a medias, corrige y repite: lo hecho queda anotado en `store.json` y no se duplica.

### 6. Entregar

- Los IDs nuevos de pases y productos que imprime el script: [roblox-game-builder](../roblox-game-builder/SKILL.md) los carga en la configuración de ofertas del juego y anótalos en el catálogo del GDD. Desde que se vuelve a publicar el juego, las compras son reales.
- Lo que queda a mano: traducciones, género y cuestionario de contenido, revisar en Creator Hub que la moderación aprobó cada imagen y que el nombre y la descripción de la experiencia quedaron como se pidió.
- Separa lo comprobado (archivos, respuesta de Roblox) de lo que falta ver en la ficha publicada.
