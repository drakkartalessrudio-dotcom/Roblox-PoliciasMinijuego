--[[
	Localize · kit de UI de la fábrica (roblox-ui-designer).

	Texto del juego en varios idiomas con el inglés como base y SIN inventar identificadores:
	el texto en inglés es la clave.

	  Kit.t("Buy")                                    --> "Buy" (o "Comprar" si su Roblox está en español)
	  Kit.t("You deposited {amount}", { amount = "$45" })
	  Kit.tn("{count} star", "{count} stars", 3)      --> singular si count es 1, plural en el resto

	Las traducciones viven en src/shared/Strings.csv, que Rojo convierte en un LocalizationTable
	(ReplicatedStorage.Shared.Strings). Columnas: Key (casi siempre vacía), Source (el texto en
	inglés, igual que en el código), Context, Example y una columna por idioma ("es", "pt-br"...).
	No se escribe a mano: scripts/sync_strings.py lee el código y agrega las filas que falten.

	Qué se muestra, en orden:
	  1. si el idioma del jugador es inglés, o no hay fila para el texto: el texto tal cual
	  2. idioma exacto del jugador ("es-mx")
	  3. el mismo idioma sin región ("es") o cualquier variante suya ("es-es")
	  4. el texto en inglés
	Un texto nuevo sin sincronizar o sin traducir se ve en inglés: nunca se rompe nada.

	El idioma sale de Player.LocaleId (el idioma de Roblox del jugador) y, si el jugador lo
	cambia en el juego, del Translator de Roblox. Para probar un idioma en Studio, pon el
	atributo de texto ForceLocale (por ejemplo "es") en este ModuleScript.

	Texto del mundo (carteles, avisos de ProximityPrompt, nombres sobre los personajes): lo crea el
servidor, que no conoce el idioma del jugador. El servidor lo escribe en inglés con Text.mark("...") y
Kit/WorldText.luau lo traduce en cada cliente con Localize.translate (sin Kit.t en el servidor).

Una clave explícita (columna Key, por ejemplo "shop.open") sirve solo cuando el mismo texto
	en inglés necesita traducciones distintas según dónde aparece ("Open" una puerta o una tienda).
]]

local LocalizationService = game:GetService("LocalizationService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Localize = {}

local SOURCE_LANGUAGE = "en"
local TABLE_NAME = "Strings"

type Entry = { source: string, values: { [string]: string } }

local byKey: { [string]: Entry } = {}
local bySource: { [string]: Entry } = {}
local loaded = false
local warned: { [string]: boolean } = {}
local listeners: { (string) -> () } = {}
local translatorLocale: string? = nil

type Pattern = { pattern: string, names: { string }, entry: Entry, weight: number }
local patterns: { Pattern }? = nil
local cache: { [string]: string } = {}
local cacheSize = 0
local cacheLocale = ""

local function languageOf(locale: string): string?
	return string.match(locale, "^(%a+)")
end

local function notify()
	local locale = Localize.locale()
	for _, callback in listeners do
		task.spawn(callback, locale)
	end
end

-- Roblox avisa del cambio de idioma en el juego por el Translator del jugador.
local function watch()
	local player = Players.LocalPlayer
	if not player then
		return
	end
	script:GetAttributeChangedSignal("ForceLocale"):Connect(notify)
	player:GetPropertyChangedSignal("LocaleId"):Connect(notify)
	task.spawn(function()
		local ok, translator = pcall(function()
			return LocalizationService:GetTranslatorForPlayerAsync(player)
		end)
		if not ok or not translator then
			return
		end
		local function sync()
			local id = (translator :: any).LocaleId
			translatorLocale = if type(id) == "string" and id ~= "" then string.lower(id) else nil
		end
		sync()
		translator:GetPropertyChangedSignal("LocaleId"):Connect(function()
			sync()
			notify()
		end)
	end)
end

local function load()
	if loaded then
		return
	end
	loaded = true
	local shared = ReplicatedStorage:WaitForChild("Shared")
	local source = shared:FindFirstChild(TABLE_NAME)
	if source and source:IsA("LocalizationTable") then
		for _, raw in source:GetEntries() do
			local entry = raw :: any
			if type(entry.Source) == "string" and entry.Source ~= "" then
				local values = {}
				for locale, text in entry.Values or {} do
					if type(locale) == "string" and type(text) == "string" and text ~= "" then
						values[string.lower(locale)] = text
					end
				end
				local record: Entry = { source = entry.Source, values = values }
				if type(entry.Key) == "string" and entry.Key ~= "" then
					byKey[entry.Key] = record
				end
				-- Si el mismo texto aparece en varias filas (con contexto distinto), gana la primera.
				if not bySource[entry.Source] then
					bySource[entry.Source] = record
				end
			end
		end
	end
	watch()
end

-- Idioma que se muestra: ForceLocale, el Translator del jugador, Player.LocaleId o inglés.
function Localize.locale(): string
	local forced = script:GetAttribute("ForceLocale")
	if type(forced) == "string" and forced ~= "" then
		return string.lower(forced)
	end
	if translatorLocale then
		return translatorLocale
	end
	local player = Players.LocalPlayer
	local id = if player then player.LocaleId else nil
	return if type(id) == "string" and id ~= "" then string.lower(id) else SOURCE_LANGUAGE
end

local function pick(entry: Entry, locale: string): string
	local language = languageOf(locale)
	if language == SOURCE_LANGUAGE then
		return entry.source
	end
	local exact = entry.values[locale]
	if exact then
		return exact
	end
	if language then
		local plain = entry.values[language]
		if plain then
			return plain
		end
		-- Otra región del mismo idioma ("es-es" para un jugador "es-mx"); la primera por orden alfabético.
		local bestId: string? = nil
		for id in entry.values do
			if languageOf(id) == language and (bestId == nil or id < bestId) then
				bestId = id
			end
		end
		if bestId then
			return entry.values[bestId]
		end
	end
	return entry.source
end

local function fill(text: string, args: { [string]: any }?): string
	if not args then
		return text
	end
	-- Un marcador sin valor se deja tal cual ("{name}"): se nota y no rompe nada.
	return (string.gsub(text, "{([%w_]+)}", function(name: string)
		local value = args[name]
		if value == nil then
			return nil
		end
		return tostring(value)
	end))
end

-- Un texto con forma de clave explícita ("shop.open") que no está en la tabla es un error de escritura.
local function looksLikeKey(text: string): boolean
	return string.match(text, "^[a-z0-9_]+%.[a-z0-9_.]+$") ~= nil
end

-- Texto en el idioma del jugador, con los marcadores {nombre} reemplazados. `text` es el texto en
-- inglés (o una clave explícita de la columna Key).
function Localize.t(text: string, args: { [string]: any }?): string
	load()
	local entry = byKey[text] or bySource[text]
	local result = text
	if entry then
		result = pick(entry, Localize.locale())
	elseif looksLikeKey(text) and not warned[text] then
		warned[text] = true
		warn(`[Localize] Falta la clave "{text}" en Strings.csv`)
	end
	return fill(result, args)
end

local function escapePattern(text: string): string
	return (string.gsub(text, "[%^%$%(%)%%%.%[%]%*%+%-%?]", "%%%0"))
end

-- Las filas con marcadores ("Level {level}") se vuelven patrones para reconocer el texto ya armado
-- por el servidor ("Level 7"). Las de más texto fijo van primero.
local function buildPatterns(): { Pattern }
	local list: { Pattern } = {}
	for source, entry in bySource do
		if string.find(source, "{[%w_]+}") then
			local pieces: { string } = {}
			local names: { string } = {}
			local cursor = 1
			local fixed = 0
			for from, name, to in string.gmatch(source, "(){([%w_]+)}()") do
				local literal = string.sub(source, cursor, from - 1)
				fixed += #literal
				table.insert(pieces, escapePattern(literal))
				table.insert(pieces, "([^\n]-)") -- un marcador no cruza líneas: el texto de varias líneas se traduce por líneas
				table.insert(names, name)
				cursor = to
			end
			local tail = string.sub(source, cursor)
			fixed += #tail
			table.insert(pieces, escapePattern(tail))
			table.insert(list, { pattern = "^" .. table.concat(pieces) .. "$", names = names, entry = entry, weight = fixed })
		end
	end
	table.sort(list, function(a, b)
		return a.weight > b.weight
	end)
	return list
end

local function translateLine(text: string, locale: string): string?
	local exact = bySource[text]
	if exact then
		return pick(exact, locale)
	end
	if not patterns then
		patterns = buildPatterns()
	end
	for _, candidate in patterns :: { Pattern } do
		local captures = { string.match(text, candidate.pattern) }
		if captures[1] ~= nil then
			local values: { [string]: any } = {}
			for index, name in candidate.names do
				values[name] = captures[index]
			end
			return fill(pick(candidate.entry, locale), values)
		end
	end
	return nil
end

-- Traduce un texto que ya está armado y en inglés (el que el servidor puso en un cartel o un
-- ProximityPrompt), sin avisos si no hay fila: lo reconoce igual, con o sin marcadores, y por líneas
-- si tiene saltos. Si no hay traducción devuelve el mismo texto.
function Localize.translate(text: string): string
	load()
	if not string.find(text, "%a") then
		return text
	end
	local locale = Localize.locale()
	if languageOf(locale) == SOURCE_LANGUAGE then
		return text
	end
	if cacheLocale ~= locale then
		cache, cacheSize, cacheLocale = {}, 0, locale
	end
	local known = cache[text]
	if known then
		return known
	end
	local result = translateLine(text, locale)
	if not result and string.find(text, "\n", 1, true) then
		local lines = string.split(text, "\n")
		for index, line in lines do
			lines[index] = translateLine(line, locale) or line
		end
		result = table.concat(lines, "\n")
	end
	result = result or text
	-- Los textos con nombres de jugadores no se repiten: la memoria se vacía al llenarse.
	if cacheSize >= 500 then
		cache, cacheSize = {}, 0
	end
	cache[text] = result
	cacheSize += 1
	return result
end

-- Texto con plural: `one` si count es 1 y `other` en el resto, ambos en inglés; {count} ya viene en
-- los marcadores. Cada forma es su propia fila (Source) con su traducción. Los idiomas con más de
-- dos formas (ruso, polaco, árabe) necesitan reglas propias.
function Localize.tn(one: string, other: string, count: number, args: { [string]: any }?): string
	local merged: { [string]: any } = { count = count }
	if args then
		for name, value in args do
			merged[name] = value
		end
	end
	return Localize.t(if count == 1 then one else other, merged)
end

-- Llama a callback(idioma) ahora y cada vez que el jugador cambia de idioma. Las pantallas
-- vuelven a poner sus textos dentro de callback. Devuelve la función para dejar de escuchar.
function Localize.bindLocale(callback: (string) -> ()): () -> ()
	load()
	table.insert(listeners, callback)
	task.spawn(callback, Localize.locale())
	return function()
		local index = table.find(listeners, callback)
		if index then
			table.remove(listeners, index)
		end
	end
end

return Localize
