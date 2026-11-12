# Patrones de interfaz

Puntos de partida para las pantallas más comunes. Adáptalos al loop del GDD.

## HUD

- Muestra solo lo que cambia una decisión en los próximos segundos: tiempo de ronda, vidas, objetivo actual, moneda si se gasta seguido.
- Una línea principal en `top` (por ejemplo "Ronda 3 · 0:42") con fuente `heading` o `number`; lo secundario en `right` y más chico.
- Cambios importantes con `Kit.toast`, no con texto que aparece y desaparece en el HUD.
- Nada en el centro: es donde el jugador mira el juego.
- Cada elemento declara **cuándo existe**. Si no hay un estado que lo justifique, no se dibuja (ver HUD contextual).

## HUD contextual

Un HUD que muestra todo siempre le quita jerarquía a lo que importa. El patrón:

1. **Define los contextos del juego** y escríbelos en `UI.md` ("Contextos del HUD"): por ejemplo *calma* y *persecución*, *lobby* y *partida*, *explorando* y *combate*. Cada contexto sale de un atributo del servidor (`Stars`, `District`, `RoundState`), nunca de adivinar en el cliente.
2. **Un medidor de peligro no existe sin peligro.** Estrellas de búsqueda, calor, vida baja o jefe: el panel entero aparece con el primer punto y desaparece al llegar a cero. Muestra la escala completa con lo ganado y lo que falta (`★★☆☆☆☆`): el jugador ve cuánto le falta para el máximo, y eso sí cambia su decisión. Lo que se oculta es el panel entero sin peligro, no las casillas vacías (el usuario del juego de origen lo pidió así tras probar la versión sin ellas). El estado va en una línea bajo las estrellas y solo si hay algo que decir.
3. **Progreso y peligro, en tarjetas distintas.** Nivel, XP y moneda responden "¿cómo voy?"; estrellas y vida, "¿qué me amenaza?". En paneles separados se muestran, se ocultan y se reubican por separado.
4. **En el peligro sube lo que se arriesga y baja el resto.** Con estrellas quedan el panel de búsqueda y el botín (lo que se pierde al caer); el nivel y el dinero guardado se ocultan, porque no cambian lo que haces ahora.
5. **Lo constante, fuera.** Velocidad, nombre del distrito y contadores que casi no cambian no van fijos en el HUD: un aviso al cambiar o su lugar en un menú. Si se dejan, que sea en la tarjeta de calma y no en compacto.
6. **Aparece con un fundido corto, nunca con un salto**, y respeta `GuiService.ReducedMotionEnabled` (con movimiento reducido: inmediato). Un `CanvasGroup` hace el fundido del panel completo, pero recorta lo que se dibuja fuera de él: el borde del panel (`ApplyStrokeMode.Border`) va hacia afuera, así que dale al grupo un `UIPadding` igual al grosor del borde más 2 px.
7. **Un cambio de valor se nota sin animar todo:** un destello de color en el número (de `text` a `hazard` en 0,5 s) al subir una estrella basta. No escales textos que ya tienen `TextScaled`.

Estados que no se olvidan: el valor llega tarde (muestra "Cargando…" hasta el primer atributo), el contexto cambia varias veces seguidas (los fundidos no se pisan: ignora el cambio si el estado final es el mismo) y cada función de dibujo se declara antes de que un `Kit.bindAttribute` la llame, porque `bindAttribute` ejecuta el callback en el acto.

## Texto en varios idiomas

- El texto en inglés es lo que ve todo jugador cuyo idioma no está traducido, y también la clave de su traducción: corto, claro y definitivo (cambiarlo deja sin traducir su fila). Lo que un traductor necesita (dónde aparece, qué significa) va en `Context`.
- Los textos con números o nombres llevan marcadores (`Level {level}`), nunca se pegan con `..`; el orden de las palabras cambia por idioma. Los plurales usan `Kit.tn("{count} star", "{count} stars", n)`.
- Reserva espacio: en español, portugués, francés y alemán el texto crece 30 a 40 %. Un botón de una palabra en inglés (`Buy`) necesita holgura para `Comprar`; un mensaje largo, altura para dos líneas más.
- Un aviso que cuenta algo del servidor (`notify { code }`) se traduce en la pantalla de avisos: el servidor manda el código y los valores, y cada cliente arma la frase en su idioma.
- Un cambio de idioma en pleno juego existe: las pantallas con texto fijo lo vuelven a poner dentro de `Kit.bindLocale`.
- Los íconos y los colores no sustituyen al texto, pero un ícono no se traduce: úsalos cuando el texto sea corto o repetido.
- Detalles, formato del CSV y qué verificó la fábrica en Roblox: [idiomas](localization.md).

## Pantallas bajas (celular en horizontal)

El kit activa el modo compacto con menos de 440 px de alto útil (`Kit.bindCompact`). En ese modo:

- El riel izquierdo se pliega en un botón **Menú** que despliega los demás botones en dos columnas y se pliega solo al elegir uno. Los atajos de teclado y gamepad siguen funcionando con el riel plegado.
- El riel derecho sube a la esquina superior derecha y el slot `top` ocupa el hueco entre el chat y ese riel: nada de lo que pongas arriba al centro puede medir más que ese hueco (~200 px en 640 px de ancho).
- Los botones de `actions` pasan a otra fila, hacia arriba, en lugar de salirse. Angosta cada uno (unos 104 px de ancho, 48 de alto) con `Kit.bindCompact`.
- Los mensajes largos (la pista del tutorial) van en el slot `top`, no en `bottom`: abajo están el joystick, el salto y las acciones.
- Las líneas secundarias (XP exacto, distrito, velocidad) se ocultan; la barra de progreso ya lo dice.
- Mide antes de pedir la prueba: [verificar sin Studio](../SKILL.md#4-verificar) y [lecciones](lessons.md).

## Tienda

- Botón en `left` con atajo (B en teclado, Y en gamepad).
- Ventana con `Kit.modal`: categorías con `Kit.tabs`, artículos en `Kit.grid` con una `Kit.card` por artículo, y en cada una el beneficio exacto, el precio y el botón de compra.
- Estados de cada artículo: disponible, ya comprado ("Lo tienes"), sin saldo (con lo que falta), no disponible (ID pendiente o error del servicio), comprando.
- Una categoría sin artículos muestra `Kit.status(..., "empty", ...)` con un texto que explica qué va a haber, no una ventana vacía.
- El precio en Robux lo da el módulo de monetización con el valor que devuelve Roblox; el botón abre el prompt nativo. La UI nunca confirma una compra: espera el estado del servidor.
- Lo pagado no lleva colores de alarma ni urgencia falsa ("¡solo hoy!") si no es cierto.

## Menús y ventanas

- Una ventana a la vez; abrir otra cierra la anterior (`Kit.modal` lo hace solo).
- Siempre se puede salir: botón de cerrar visible, B en gamepad y el mismo atajo que la abrió. El botón vive en una cabecera fija, nunca al final del contenido: en un celular en horizontal la pantalla mide ~360 px de alto y la ventana no cabe. El contenido se desplaza dentro de la ventana, que nunca es más alta que la capa.
- Revisa cada ventana con el alto más bajo (celular horizontal, ~640 × 360 sin la barra superior de Roblox) y comprueba que el botón de cerrar se ve y se puede tocar.
- En gamepad el foco cae en el botón más probable al abrir.
- Los textos explican la consecuencia de la acción ("Reiniciar nivel: vuelves al checkpoint"), no solo su nombre.

## Fin de ronda y resultados

- Primero el resultado del jugador (ganó, puesto, recompensa), después el ranking.
- Tiempo visible hasta la siguiente ronda y un botón para salir al lobby si corresponde.
- La recompensa que muestra la UI es la que confirmó el servidor.

## Onboarding

- La primera instrucción coincide con el primer paso del funnel del GDD y se va sola cuando el jugador la cumple.
- Mensajes de uno en uno, cortos, con el control de la entrada actual (`Kit.Input.hint`).
- Quien vuelve no ve el tutorial completo.

## Viajes entre places

- Antes de viajar, una pantalla breve que diga a dónde va el jugador. Durante el viaje Roblox muestra su pantalla de carga; `TeleportService:SetTeleportGui` la reemplaza por una propia, pero sus scripts no corren: solo imagen y texto fijos.
- Si el viaje falla, el servidor pone en el jugador el atributo `TravelFailed` con el destino: un `Kit.toast` que diga que no se pudo y que puede volver a intentar. El jugador sigue jugando donde estaba.
- En Studio no hay viajes: la pantalla de viaje se prueba en la experiencia publicada.

## Notificaciones

- `Kit.toast` para logros, recompensas y avisos breves; nunca para información que el jugador necesita después (eso va en el HUD o en una ventana).
- Sin acumular: si llegan muchas seguidas, agrúpalas ("+3 monedas" en lugar de tres avisos).
