--[[
	WorldText · kit de UI de la fábrica (roblox-ui-designer). Cópialo sin cambios.

	Traduce en cada cliente el texto que el servidor pone en el mundo: carteles (SurfaceGui y
	BillboardGui de Workspace) y los textos de los ProximityPrompt (ActionText y ObjectText). El
	servidor no conoce el idioma de cada jugador, así que lo escribe en inglés con Text.mark("..."):

	  prompt.ActionText = Text.mark("Rescue")
	  title.Text = Text.mark("Level {level}", { level = 7 })

	Aquí cada cliente reconoce ese texto en Strings.csv (con o sin marcadores, por líneas si tiene
	saltos) y lo cambia por el de su idioma. Si el servidor vuelve a escribir el texto, se traduce de
	nuevo; si el jugador cambia de idioma, se vuelve a poner todo. Lo llama Kit.start().

	Un texto sin fila se queda en inglés. Para que un cartel no se traduzca (un nombre propio, un
	número, el nombre de un jugador) basta con no escribirlo con Text.mark: si no hay fila no cambia;
	para excluir un objeto entero, ponle el atributo NoLocalize = true, y para excluir solo una
	propiedad (el ObjectText de un prompt que muestra el nombre de un jugador), NoLocalizeObjectText
	o NoLocalizeText = true. Se mira cada vez que se traduce: ponlo antes de escribir el texto. Los
	cartelitos que no son del mundo (la interfaz del jugador) no se tocan: esos usan Kit.t.
]]

local Workspace = game:GetService("Workspace")

local Localize = require(script.Parent:WaitForChild("Localize"))

local WorldText = {}

local PROPS: { [string]: { string } } = {
	ProximityPrompt = { "ActionText", "ObjectText" },
	TextLabel = { "Text" },
	TextButton = { "Text" },
}

type Tracked = { source: { [string]: string }, shown: { [string]: string } }

local tracked: { [Instance]: Tracked } = setmetatable({}, { __mode = "k" }) :: any
local started = false

-- Pone en pantalla la traducción del texto original. `shown` recuerda lo que escribimos para no
-- confundirlo con un cambio del servidor.
local function render(instance: Instance, state: Tracked, prop: string)
	local target: any = instance
	local keep = instance:GetAttribute("NoLocalize") == true or instance:GetAttribute("NoLocalize" .. prop) == true
	local shown = if keep then state.source[prop] else Localize.translate(state.source[prop])
	state.shown[prop] = shown
	if target[prop] ~= shown then
		target[prop] = shown
	end
end

local function track(instance: Instance, props: { string })
	local state: Tracked = { source = {}, shown = {} }
	tracked[instance] = state
	local target: any = instance
	for _, prop in props do
		state.source[prop] = target[prop]
		render(instance, state, prop)
		instance:GetPropertyChangedSignal(prop):Connect(function()
			local current: string = target[prop]
			if current == state.shown[prop] then
				return
			end
			state.source[prop] = current
			render(instance, state, prop)
		end)
	end
end

local function consider(instance: Instance)
	local props = PROPS[instance.ClassName]
	if not props or tracked[instance] then
		return
	end
	if instance.ClassName ~= "ProximityPrompt" then
		if not (instance:FindFirstAncestorWhichIsA("SurfaceGui") or instance:FindFirstAncestorWhichIsA("BillboardGui")) then
			return
		end
	end
	track(instance, props)
end

function WorldText.start()
	if started then
		return
	end
	started = true
	Workspace.DescendantAdded:Connect(consider)
	for _, instance in Workspace:GetDescendants() do
		consider(instance)
	end
	-- Al cambiar de idioma se vuelve a poner todo lo que ya se conoce.
	Localize.bindLocale(function()
		for instance, state in tracked do
			for prop in state.source do
				render(instance, state, prop)
			end
		end
	end)
end

return WorldText
