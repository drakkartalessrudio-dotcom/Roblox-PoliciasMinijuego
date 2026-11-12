--[[
	Format · utilidades de texto de la interfaz (números con separador de miles, tiempos y
	mensajes de error del servidor). No es una pantalla. Los textos están en inglés y Localize los traduce.
]]

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Localize = require(script.Parent:WaitForChild("Kit"):WaitForChild("Localize"))
local Text = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Text"))

local Format = {}

-- Idiomas que separan los miles con punto; el resto (inglés incluido) usa coma.
local DOT_THOUSANDS = { es = true, pt = true, de = true, it = true, id = true, tr = true, vi = true, nl = true }

function Format.number(value: number): string
	local text = tostring(math.floor(value + 0.5))
	local separator = if DOT_THOUSANDS[string.match(Localize.locale(), "^(%a+)") or "en"] then "." else ","
	local result = text:reverse():gsub("(%d%d%d)", "%1" .. separator):reverse()
	return (result:gsub("^" .. string.gsub(separator, "%p", "%%%0"), ""))
end

function Format.money(value: number): string
	return "$" .. Format.number(value)
end

function Format.minutes(seconds: number): string
	return `{math.floor(seconds / 60)} min`
end

function Format.clock(seconds: number): string
	seconds = math.max(0, math.floor(seconds))
	return string.format("%d:%02d", seconds // 60, seconds % 60)
end

-- Texto para cada código de error que manda el servidor en notify { kind = "error" }.
local ERRORS: { [string]: string } = {
	away = Text.mark("You can only do that at a Hideout or in the lobby"),
	wanted = Text.mark("You're wanted: lose the cops first"),
	funds = Text.mark("You can't afford that"),
	locked = Text.mark("You don't have that yet"),
	level = Text.mark("You need a higher level"),
	max = Text.mark("Already maxed out"),
	owned = Text.mark("You already have it"),
	pending = Text.mark("Coming soon"),
	data = Text.mark("Your progress can't be saved right now"),
	empty = Text.mark("Nothing to collect"),
	cooldown = Text.mark("Still recharging"),
	busy = Text.mark("You're already doing another prank"),
	far = Text.mark("You're too far away"),
	party = Text.mark("Band members need to be nearby"),
	arrested = Text.mark("You can't do that while arrested"),
	dead = Text.mark("You can't do that right now"),
	full = Text.mark("The band is full"),
	closed = Text.mark("That band isn't open"),
	already = Text.mark("You're already in a band"),
	expired = Text.mark("The invitation expired"),
	target_busy = Text.mark("That player is already in a band"),
	not_leader = Text.mark("Only the band leader can do that"),
	no_band = Text.mark("Create a band first"),
	clean = Text.mark("You have no stars"),
	fast = Text.mark("Too fast: try again"),
	late = Text.mark("Time's up"),
	unavailable = Text.mark("Not available"),
	plot_have = Text.mark("You already have a plot: release it to claim another"),
	plot_taken = Text.mark("That plot already has an owner"),
	here = Text.mark("You're already there"),
	unknown = Text.mark("That destination doesn't exist"),
	studio = Text.mark("Travel between places doesn't work in Studio"),
	failed = Text.mark("Couldn't travel, try again"),
}

function Format.error(code: string?): string
	return Localize.t(ERRORS[code or ""] or "Something went wrong")
end

return Format
