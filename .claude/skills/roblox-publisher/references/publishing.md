# Medidas, proveedores y subida

Verificado el 8 de diciembre de 2026. Vuelve a mirar las fuentes si algo falla: varias APIs están en beta.

## Medidas

| Imagen | Final que escribe `finalize` | Regla de Roblox |
| --- | --- | --- |
| Icono del juego | 512 × 512 PNG | Cuadrado, 512 o más; se ve hasta en 150 px |
| Miniatura | 1920 × 1080 JPG | 16:9; hasta 10 en la página del juego; menos de 3 MB |
| Game Pass y Developer Product | 512 × 512 PNG | Hasta 512 × 512 y 5 MB; se recorta en círculo |

Fuentes: [iconos](https://create.roblox.com/docs/production/publishing/experience-icons), [miniaturas](https://create.roblox.com/docs/production/publishing/thumbnails), [pases](https://create.roblox.com/docs/production/monetization/game-passes). Todo pasa por moderación antes de que otros lo vean.

## Proveedores

| Nombre | Qué es | Necesita | Notas |
| --- | --- | --- | --- |
| `cloudflare` | FLUX schnell por API | `CF_ACCOUNT_ID`, `CF_API_TOKEN` | Solo 1024 × 1024. Segundos y casi sin cuota |
| `cloudflare-hd` | Leonardo Lucid Origin por API | Lo mismo | Acepta 16:9. La cuota gratis (10 000 neurons al día) alcanza para pocas |
| `gemini` | gemini.google.com en Chrome | Playwright y sesión | Admite imagen de referencia |
| `copilot` | copilot.microsoft.com en Edge | Playwright y sesión | Modelo de OpenAI; abre ventana (sin ella pierde la sesión) |
| `pollinations` | API sin cuenta | Nada | Pone marca de agua: solo borradores |

`gemini` y `copilot` manejan la página web como lo haría una persona: dejan de funcionar cuando la página cambia, y las condiciones de esos servicios pueden no permitir automatizarlos (el riesgo es sobre la cuenta del usuario; dilo la primera vez). El perfil con la sesión se guarda en `~/.roblox-factory/profiles` (o `ROBLOX_FACTORY_PROFILES`), nunca dentro del juego. Los precios de Cloudflare: [pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/).

## Qué hace `publish.py`

| Sección | Llamada | Permisos |
| --- | --- | --- |
| `listing` | `PATCH /cloud/v2/universes/{u}/places/{p}?updateMask=displayName,description` | `universe.place:write` |
| `icon` | Sube una Image y `PATCH /assets/v1/assets/{placeId}?updateMask=icon` | `asset:read`, `asset:write` |
| `thumbnails` | Sube las Image y `PATCH /assets/v1/assets/{placeId}?updateMask=previews` (reemplaza la lista) | `asset:read`, `asset:write` |
| `abtest` | `POST .../thumbnail-personalization-api/v1/universes/{u}/thumbnails/uploads` (campo `files`) y `personalization/create` o `/update` | `universe.thumbnail:read`, `universe.thumbnail:write` |
| `passes` | `POST` o `PATCH /game-passes/v1/universes/{u}/game-passes` (multipart, `imageFile`) | `game-pass:read`, `game-pass:write` |
| `products` | `POST` o `PATCH /developer-products/v2/universes/{u}/developer-products` | `developer-product:read`, `developer-product:write` |

Para saber el dueño del juego usa `universe:read` (o `"creator": {"userId": "..."}` en `store.json`). `--remote` usa además `universe.place:read`.

Fuentes: [icono y miniaturas](https://create.roblox.com/docs/cloud/guides/experience-icons-and-thumbnails), [game passes](https://create.roblox.com/docs/cloud/reference/features/game-passes), [developer products](https://create.roblox.com/docs/cloud/reference/features/developer-products), [places](https://create.roblox.com/docs/cloud/reference/features/places).

## Autenticación

**MCP de Studio** (por defecto): abre un place de la experiencia en Studio y activa en *Assistant Settings → MCP Permissions* los permisos de la tabla para ese juego y la carpeta `store/final` como carpeta aprobada. No hace falta ninguna clave. Roblox avisa que algunos endpoints aceptan API key pero no el token del MCP.

**API key** (`ROBLOX_API_KEY`): se crea en Creator Hub, limitada a la experiencia, con los permisos de la tabla. La guía de icono y miniaturas pide además dar a la clave, en *Access Permissions → assets*, Read y Write sobre el juego. La clave va en la variable de entorno, nunca en un archivo del proyecto.

## Sin probar o sin resolver

- Ninguna llamada de escritura de `publish.py` se probó todavía contra una experiencia real.
- Icono y miniaturas por el MCP: el API pide multipart sin archivo y el MCP solo arma multipart con uno, así que se adjunta una parte de relleno (`unused`). Si Roblox la rechaza, usa `ROBLOX_API_KEY` con `--only icon,thumbnails`.
- La documentación no dice si cambiar nombre y descripción del place inicial cambia los de la experiencia: compruébalo en la página del juego.
- La prueba de portada usa una API **experimental** y no se probó contra una experiencia real. La documentación no dice cuánto tráfico hace falta, cuánto dura ni cómo avisa una subida fallida, y no hay API para leer los resultados.
- Insignias (badges): no se generan ni se crean.
- Juegos de un grupo: usa `"creator": {"groupId": "..."}`.
