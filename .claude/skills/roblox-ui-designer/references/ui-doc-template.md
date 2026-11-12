# Plantilla de `design/UI.md`

Copia esta estructura en `<Juego>/design/UI.md`. Ejemplo completo: [UI.md del obby](../assets/example/UI.md). `check_ui.py` lee los módulos de la tabla de pantallas (`Screens/<Nombre>.luau`).

```markdown
# Interfaz de <Juego>

Fuente: `GDD.md` (loop, onboarding, plataformas y Estado para la UI) y `design/ART.md` (estilo). Código: `src/client/UI/` con el kit de la fábrica sin cambios. Verificado con `check_ui.py` el <fecha>: <resultado>.

## Principios

1. **<Regla corta>.** <Qué decide.>

## Pantallas

| Pantalla | Módulo | Dónde | Qué muestra | Estado que usa |
| --- | --- | --- | --- | --- |
| HUD | `Screens/Hud.luau` | Slot `top` | <...> | <atributos o remotes> |

## Contextos del HUD

| Elemento | <Contexto A, p. ej. calma> | <Contexto B, p. ej. persecución> | Estado que lo decide |
| --- | --- | --- | --- |
| <Medidor de peligro> | Oculto | Visible solo con lo que tiene | `<atributo>` |
| <Progreso> | Visible | Oculto | `<atributo>` |

Cada elemento del HUD dice cuándo existe. Lo que no cambia una decisión no va fijo.

## Flujos

<Pantalla → pantalla, con qué acción, en texto.>

## Distribución por plataforma

| Elemento | PC (teclado y ratón) | Celular y tableta | Consola (gamepad) |
| --- | --- | --- | --- |

Zonas que no se usan: <chat, barra superior, controles táctiles y cualquier otra>.

**Pantallas bajas (modo compacto, menos de 440 px de alto):** <qué se achica, qué se oculta, qué pasa a otro slot y dónde va cada mensaje largo>.

## Estados

| Pantalla | Cargando | Vacío | Error o no disponible | Normal |
| --- | --- | --- | --- | --- |

## Idiomas

Idioma base: inglés. Idiomas con traducción: <es, pt...>. Faltan: <idiomas prometidos sin traducir>. Glosario de términos del juego (una traducción por concepto): <término → inglés → idiomas>. Texto del mundo que aún no se traduce (carteles, prompts, nombres sobre personajes): <lista>. Fuentes del tema con el alfabeto de cada idioma: <sí/no por idioma>. Textos que crecen más de lo que cabe en 640 × 360: <cuáles y qué se hizo>.

## Accesibilidad

<Tamaño de texto, movimiento reducido, contraste, acciones sin depender de un solo dispositivo.>

## Verificación en Studio

<Zonas con DebugZones, dispositivos del emulador, gamepad. Si el celular se midió con un modelo y no con el emulador, anota los supuestos y las medidas.>

## Pendientes

<Pedidos al builder (estado o remotes que faltan), al art director o a monetización, con el formato del GDD.>
```
