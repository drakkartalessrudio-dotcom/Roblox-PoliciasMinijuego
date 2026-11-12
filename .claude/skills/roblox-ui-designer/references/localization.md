# Idiomas: inglés base y traducciones

Regla de la fábrica: **el idioma base de todo texto que ve el jugador es el inglés**, y el juego soporta varios idiomas. Si el Roblox del jugador está en un idioma que el juego tiene traducido, ve ese idioma; si no, ve inglés. Ninguna pantalla escribe una frase en otro idioma dentro del código.

## Cómo funciona la localización en Roblox

Verificado el 12 de noviembre de 2026 en la documentación de Creator Hub ([localización](https://create.roblox.com/docs/production/localization), [traducción automática](https://create.roblox.com/docs/production/localization/automatic-translations), [contenido dinámico](https://create.roblox.com/docs/production/localization/translate-dynamic-content), [localizar con scripts](https://create.roblox.com/docs/production/localization/localize-with-scripting), [agregar contenido fuente](https://create.roblox.com/docs/production/localization/add-source-content)).

| Pieza | Qué es | Lo que dice la documentación |
| --- | --- | --- |
| Idioma fuente | El idioma en que está escrito el juego. Se fija en Creator Hub: Manage Experience → Audience → Localization → Source Language | Solo uno a la vez. **Por defecto es el idioma de tu cuenta de Roblox**: si la tuya está en español, hay que cambiarlo a inglés antes de empezar a localizar |
| Tabla de localización (nube) | Una tabla por experiencia, con columnas Key, Source, Context, Example y una por idioma. Se importa y exporta como CSV | Máximo 10 000 entradas, 2 MB y 1 000 entradas cambiadas por carga. Cargar un CSV actualiza entrada por entrada (no reemplaza la tabla); una traducción editada a mano queda bloqueada como manual |
| Traducción automática | Roblox captura el texto de la interfaz (Automatic Text Capture) y lo traduce con una máquina | Solo rellena entradas **en blanco**, nunca pisa una traducción existente. Solo captura objetos con `AutoLocalize` activo. 19 idiomas (árabe, chino simplificado y tradicional, inglés, francés, alemán, hindi, indonesio, italiano, japonés, coreano, polaco, portugués, ruso, español, tailandés, turco, vietnamita). Cuota inicial y mensual medida por caracteres e idioma ("hello" a 10 idiomas son 50). Puede tardar "hasta unos días"; la captura desde Studio, 1 a 2 minutos |
| Ajuste del jugador | Cada jugador tiene "Automatic Translations" en su cuenta | Si está activo, el nombre, la descripción y el texto del juego se le traducen |
| Texto armado por script | Frases con números, nombres o piezas pegadas | La traducción automática "puede perder" el texto generado durante el juego. La vía oficial es una clave con parámetros (`{race_time:fixed} seconds`) y `Translator:FormatByKey` o `Translator:Translate` |
| API de traducción en tiempo real | Open Cloud, para traducir texto escrito por jugadores | "En desarrollo temprano y sujeta a cambios". Solo corre en servidores reales (no en Studio) y tiene límites por minuto. No es para el texto del juego |
| Qué queda fuera | Tablas de clasificación y chat por defecto, objetos de jugadores, imágenes con texto, nombres de insignias y pases | Los nombres y descripciones del juego se traducen en Creator Hub, no en el código; los de pases e insignias quedan fuera de la traducción automática |

### Lo que la documentación no dice (no lo des por hecho)

- Qué devuelve `Translator:FormatByKey` o `Translate` cuando falta la clave o la traducción para el idioma del jugador (los foros hablan de un error en `FormatByKey` con una clave inexistente).
- Si una tabla de localización dentro del lugar (la que Rojo crea desde un CSV) se usa en el juego publicado igual que la de la nube.
- Qué idioma gana si el idioma de Roblox y el del dispositivo difieren, y si `Player.LocaleId` es el de la cuenta de Roblox.
- Cómo se resuelve una región (`es-mx`) cuando solo hay `es`.

Por eso el kit **no depende de ninguna de las cuatro**: lee la tabla con `LocalizationTable:GetEntries()` (documentado) y resuelve idioma y respaldo en código propio (`Kit/Localize.luau`).

## Cómo lo resuelve la fábrica: el texto en inglés es la clave

Nadie inventa identificadores. El código escribe el texto en inglés y el CSV lo usa como clave (columna `Source`), igual que gettext y que `Translator:Translate` de Roblox, que también busca por `Source`.

```lua
label.Text = Kit.t("Buy")
toast(Kit.t("You deposited {amount}", { amount = Format.money(45) }))
label.Text = Kit.tn("{count} star", "{count} stars", stars)
```

1. **`src/shared/Strings.csv`** guarda las traducciones. Columnas: `Key,Source,Context,Example,es,pt,...`. `Key` casi siempre queda vacía; `Source` es el texto en inglés tal cual está en el código; `Context` lo llena la herramienta con el archivo donde aparece; cada idioma tiene su columna (código de idioma de Roblox: `es`, `pt-br`, `fr`...). Rojo lo convierte en un `LocalizationTable` en `ReplicatedStorage.Shared.Strings`. UTF-8, con comillas si el texto lleva comas.
2. **`scripts/sync_strings.py` mantiene el CSV**: lee el código, agrega una fila por cada texto nuevo, no toca las traducciones que ya existen y avisa de las filas que el código ya no usa. Se corre después de escribir pantallas: `python sync_strings.py <juego> --locales es`.
3. **`Kit.t(texto, marcadores?)`** devuelve el texto en el idioma del jugador. Orden: si el jugador está en inglés o el texto no tiene fila → el texto tal cual; si no, idioma exacto (`es-mx`) → mismo idioma sin región (`es`) o cualquier variante (`es-es`) → inglés. **Un texto sin traducir se ve en inglés; nada se rompe.** El idioma sale de `Player.LocaleId` y, si el jugador lo cambia dentro del juego, del `Translator` de Roblox.
4. **`Kit.tn(uno, otros, cantidad)`** elige el singular si la cantidad es 1 y el plural en el resto; cada forma es su propia fila. `{count}` queda disponible. Los idiomas con más de dos formas (ruso, polaco, árabe) necesitan reglas propias.
5. **Datos con texto** (nombre de una herramienta en `Catalog`, una pista en `Config`): se escriben en inglés dentro de `Text.mark("...")` (`src/shared/Text.luau`, no hace nada salvo señalar el texto) y la UI los muestra con `Kit.t(dato.name)`. Un dato que debe seguir siendo un literal (un valor de `Config` que LiveOps ajusta) lleva el comentario `-- @text` al lado: `HintText = "Jump and avoid the lava", -- @text`. Sin ninguna de las dos marcas, la herramienta no ve el texto porque `Kit.t(variable)` no se puede leer.
6. **Una clave explícita** (columna `Key`, por ejemplo `shop.open`) solo hace falta cuando el mismo texto en inglés necesita dos traducciones distintas ("Open" una puerta o una tienda). Se escribe la fila a mano y el código pide `Kit.t("shop.open")`. Una clave explícita que falta es un error; un texto que falta es un aviso.
7. **Pestañas:** `Kit.tabs(padre, { "Missions", "Ascension" })` y `tabs.pages["Missions"]` usan el nombre en inglés como id; el kit muestra la traducción y `sync_strings.py` lee los nombres.
8. **`Kit.bindLocale(function(idioma) … end)`** vuelve a poner los textos cuando el jugador cambia de idioma.
9. **`AutoLocalize` queda en `false`** en todo texto del kit: ya llega traducido, y si el sistema automático de Roblox lo capturara llenaría la tabla de la nube con textos en otros idiomas.
10. **Probar un idioma en Studio:** pon el atributo de texto `ForceLocale` (por ejemplo `es`) en el ModuleScript `Kit.Localize`.

### Cambiar un texto en inglés

El texto es la clave: si corriges `"Buy now"` por `"Buy"`, la traducción vieja queda sin uso y el texto nuevo sin traducir. `sync_strings.py` te avisa de las dos cosas. Para corregir solo una errata sin perder la traducción, edita la fila del CSV y el código a la vez.

## Cómo se escribe un texto

- **Una frase, un texto.** Nunca pegues frases: `"You have " .. n .. " coins"` no se puede traducir porque el orden de las palabras cambia por idioma. Escribe `Kit.t("You have {coins} coins", { coins = n })`.
- **Plurales** con `Kit.tn`, nunca con `if n == 1`.
- **Texto de datos** con `Text.mark`; nada de frases en español ni en inglés sin marcar en `Catalog`, `Config` o `Tuning`.
- **El servidor manda códigos y valores, no frases.** `notify { code = "away" }` y la UI decide el texto con `Kit.t("You can only do that at a Hideout")`. Así el idioma lo decide cada cliente.
- **Contexto para quien traduce:** la herramienta llena `Context` con el archivo; mejora la columna a mano ("Button that opens the shop") en los textos ambiguos. `Example` muestra un valor real si hay marcadores.
- **Números y dinero:** formatea con la función del juego (`Format`) y pásalo como marcador. Hoy el separador de miles y de decimales no cambia por idioma: anótalo en `UI.md` si el juego lo necesita.
- **Teclas** (`E`, `B`) no se traducen; la frase que las rodea sí: `Press {key} to paint`.
- **Nombres propios** del juego (marca, personajes) van en el `Source` tal cual y se copian a cada idioma.
- **Glosario.** Cada término del juego tiene una sola traducción en todas partes (en TravesurasBrainrot: Botín = Loot, Guarida = Hideout, travesura = prank). Escríbelo en la sección "Idiomas" de `UI.md` antes de traducir; evita que el mismo concepto salga con tres nombres. Los nombres con humor (una travesura, un distrito) se *adaptan*, no se calcan: "Timbrazo y a correr" es "Ding-Dong Dash", no "Doorbell and Run".

## Espacio y fuentes

- El texto en español, portugués, francés y alemán suele ser **30 a 40 % más largo** que en inglés. Los textos del kit escalan (`TextScaled`) pero con mínimo de 14 px: deja holgura o altura para dos líneas.
- Las fuentes del tema pueden no tener todos los alfabetos (una fuente decorativa casi nunca tiene cirílico, árabe, tailandés ni asiáticos). Antes de prometer un idioma, comprueba que `Theme.json` tenga fuente para su alfabeto o pide al art director una de respaldo.
- Los idiomas de derecha a izquierda (árabe, hebreo) no están resueltos por el kit: no los ofrezcas sin una pasada de diseño.

## Traducir sin hacerlo a mano

La herramienta crea las filas, pero no traduce. Hay tres caminos y se pueden combinar:

1. **Claude o un traductor humano:** `python sync_strings.py <juego> --pending es` imprime en JSON lo que falta (`{"Buy": ""}`); se rellena y `--apply es.json --locale es` lo escribe en el CSV. Es lo más rápido para un idioma, y un humano debería revisar el texto con tono (bromas, nombres de travesuras).
2. **Traducción automática de Roblox** (propuesta, **no probada de punta a punta**): sube `Strings.csv` a la tabla de la nube (Creator Hub → Localization) con los idiomas activados; Roblox rellena las entradas en blanco. Descarga la tabla y copia las traducciones al CSV. Cuenta el costo en caracteres por idioma.
3. **A mano** en una hoja de cálculo (guardando como CSV UTF-8: Excel suele guardar en Windows-1252 y rompe las tildes).

## Verificar

`check_ui.py` revisa `Strings.csv` (UTF-8, cabecera, filas repetidas, `Source` vacío o con letras que el inglés no usa, marcadores `{nombre}` que una traducción añade o pierde, idiomas sin traducir), que cada texto del código tenga su fila, las filas sin uso y las claves explícitas que faltan. En las pantallas avisa de texto escrito a mano sin `Kit.t` (`text = "Buy"`, `Kit.toast("Saved")`) y de texto fijo con letras que el inglés no usa. `sync_strings.py --check` sale con 1 si falta alguna fila.

No oye el tono ni prueba lo que se ve. Un texto armado en una variable y pasado a `Kit.t(variable)` no se puede leer: si viene de datos, usa `Text.mark`.

## Texto del mundo (carteles, avisos, nombres sobre los personajes)

Lo crea el servidor, que no sabe en qué idioma juega cada uno, así que no puede llamar a `Kit.t`. La regla es la misma, con una pieza más:

1. El servidor escribe el texto **en inglés dentro de `Text.mark`**, que además acepta marcadores: `prompt.ActionText = Text.mark("Rescue")`, `title.Text = Text.mark("Level {level}", { level = 7 })` (el servidor manda "Level 7" ya armado).
2. `sync_strings.py` lo lee como cualquier otro texto y le agrega su fila.
3. `Kit/WorldText.luau` (lo arranca `Kit.start()`) vigila `Workspace` en cada cliente: los `TextLabel` y `TextButton` dentro de un `SurfaceGui` o `BillboardGui`, y el `ActionText` y `ObjectText` de cada `ProximityPrompt`. Reconoce el texto en `Strings.csv` con `Localize.translate` (con marcadores: "Level 7" encaja con la fila "Level {level}"; con saltos de línea, línea por línea) y lo cambia por el del idioma del jugador. Si el servidor lo vuelve a escribir se traduce de nuevo, y si el jugador cambia de idioma se repone todo.

Lo que no tiene fila se queda como está: un nombre propio, un número o el nombre de un jugador se escriben sin `Text.mark`. Un objeto que no debe traducirse nunca lleva el atributo `NoLocalize = true`, y una propiedad suelta `NoLocalizeText`, `NoLocalizeActionText` o `NoLocalizeObjectText` (se mira al traducir: ponlo antes de escribir el texto). **El nombre de un jugador siempre se marca así**: un nombre que coincida con una fila con marcadores ("Level 5") se traduciría. Los marcadores no cruzan líneas. `check_ui.py` avisa de un `ActionText`, `ObjectText` o `.Text` del servidor escrito sin `Text.mark`; no ve los textos que se pasan como argumento a una función propia (`addSign(..., "TEXTO")`): márcalos también.

Pendiente de probar en Studio: `Player.LocaleId` con la cuenta en español, `ForceLocale`, el cambio de idioma dentro del juego, que el CSV sin columna `Key` se lea igual en el juego publicado, y el largo de los textos en 640 × 360.
