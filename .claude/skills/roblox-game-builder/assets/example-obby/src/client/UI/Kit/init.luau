--[[
	Kit · kit de UI de la fábrica (roblox-ui-designer). Cópialo sin cambios.

	Punto de entrada de la interfaz. Las pantallas del juego (src/client/UI/Screens)
	reciben este módulo y colocan sus elementos raíz en slots o en la capa modal:

	  local Kit = require(script.Parent.Parent.Kit)
	  Kit.start()
	  local status = Kit.label({ text = "", kind = "heading", parent = Kit.slot("top") })
	  Kit.button({ text = "Tienda", binding = { keyboard = Enum.KeyCode.B, gamepad = Enum.KeyCode.ButtonY },
	      parent = Kit.slot("left"), onActivated = function() shop:open() end })

	Requiere src/shared/Style.luau y src/shared/Theme.json (roblox-art-director). Todo texto
	que ve el jugador se pide con Kit.t("English text"); las traducciones viven en src/shared/Strings.csv.
	API completa en references/kit.md del skill.
]]

local Components = require(script:WaitForChild("Components"))
local Input = require(script:WaitForChild("Input"))
local Layout = require(script:WaitForChild("Layout"))
local Localize = require(script:WaitForChild("Localize"))
local WorldText = require(script:WaitForChild("WorldText"))

local Kit = {}

Kit.Input = Input

-- Texto en varios idiomas, con el inglés como base (ver Localize.luau y references/localization.md).
Kit.t = Localize.t
Kit.tn = Localize.tn
Kit.locale = Localize.locale
Kit.bindLocale = Localize.bindLocale

-- Crea capas y slots y el botón "Menú" del riel izquierdo (visible solo en modo compacto) y traduce el
-- texto que el servidor pone en el mundo (carteles y avisos, ver WorldText.luau).
function Kit.start()
	Layout.start()
	Layout.attachMenu(Components.button)
	WorldText.start()
end
Kit.refresh = Layout.refresh
Kit.slot = Layout.slot
Kit.layer = Layout.layer
Kit.scale = Layout.scale
Kit.chatRect = Layout.chatRect
Kit.touchRects = Layout.touchRects
Kit.compact = Layout.compact
Kit.bindCompact = Layout.bindCompact

Kit.panel = Components.panel
Kit.label = Components.label
Kit.button = Components.button
Kit.modal = Components.modal
Kit.toast = Components.toast
Kit.tabs = Components.tabs
Kit.grid = Components.grid
Kit.card = Components.card
Kit.status = Components.status
Kit.bindAttribute = Components.bindAttribute

return Kit
