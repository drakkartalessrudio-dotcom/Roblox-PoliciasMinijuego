--[[
	Alerts: los avisos breves del juego. Convierte los mensajes `notify` del servidor en
	toasts legibles (travesura completada, estrellas, escape, arresto, subida de nivel,
	depósito, errores…). No decide nada: solo cuenta lo que el servidor ya resolvió.
]]

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Net = require(Shared:WaitForChild("Net"))
local Text = require(Shared:WaitForChild("Text"))
local Format = require(script.Parent.Parent:WaitForChild("Format"))

local Alerts = {}

local ABILITIES = {
	vapor = Text.mark("Steam! You're slower for a moment"),
	red = Text.mark("A net fell from the helicopter on you!"),
	grito = Text.mark("The Commissioner yells and stuns you!"),
}

local FAIL = {
	failed = Text.mark("You failed the prank"),
	fast = Text.mark("Too fast: doesn't count"),
	late = Text.mark("Time's up"),
	slow = Text.mark("You stayed too close to the doorbell"),
	spotted = Text.mark("You were seen! The prank was cut short"),
}

function Alerts.mount(Kit: any)
	local handlers: { [string]: (data: any) -> () } = {
		mischief = function(data)
			local parts = {
				Kit.t("{name}: +{money} · +{xp} XP", { name = Kit.t(data.name), money = Format.money(data.money), xp = Format.number(data.xp) }),
			}
			if data.combo then
				table.insert(parts, Kit.t("Combo!"))
			end
			if data.party and data.party > 1 then
				table.insert(parts, Kit.t("Band x{count}", { count = data.party }))
			end
			Kit.toast(table.concat(parts, " · "), 3)
			if data.full then
				Kit.toast(Kit.t("Loot full: deposit it at a Hideout"), 4)
			end
		end,
		mischief_failed = function(data)
			Kit.toast(Kit.t(FAIL[data.reason] or "The prank didn't work"), 3)
		end,
		stars = function(data)
			Kit.toast(Kit.tn("{count} star: run!", "{count} stars: run!", data.stars), 3)
		end,
		escaped = function(data)
			Kit.toast(Kit.t("You escaped! +{xp} XP", { xp = Format.number(data.xp) }), 4)
		end,
		arrested = function(data)
			Kit.toast(Kit.t("You got caught! If a bandmate arrives in {window}s, they rescue you", { window = data.window }), data.window)
		end,
		arrest_result = function(data)
			if data.rescued then
				Kit.toast(Kit.t("{by} rescued you! You lost {lost}", { by = data.by or Kit.t("A bandmate"), lost = Format.money(data.lost) }), 4)
			else
				Kit.toast(Kit.t("You lost {lost} of Loot", { lost = Format.money(data.lost) }), 4)
			end
		end,
		rescued_other = function(data)
			Kit.toast(Kit.t("You rescued {name}", { name = data.name }), 3)
		end,
		deposit = function(data)
			Kit.toast(Kit.t("You deposited {amount}", { amount = Format.money(data.amount) }), 3)
		end,
		spray = function(data)
			Kit.toast(Kit.t("Pay'n'Spray: you removed {stars} stars for {cost}", { stars = data.stars, cost = Format.money(data.cost) }), 3)
		end,
		level = function(data)
			local text = Kit.t("Level {level}!", { level = data.level })
			if data.unlocks and #data.unlocks > 0 then
				local names = {}
				for _, unlocked in data.unlocks do
					table.insert(names, Kit.t(unlocked))
				end
				text ..= " " .. Kit.t("New: {list}", { list = table.concat(names, ", ") })
			end
			Kit.toast(text, 5)
		end,
		medal = function(data)
			Kit.toast(Kit.t("Commissioner's Medal! +{money}", { money = Format.money(data.money) }), 5)
		end,
		quest_reward = function(data)
			Kit.toast(if data.weekly then Kit.t("Weekly reward: +{money}", { money = Format.money(data.money) }) else Kit.t("Daily reward: +{money}", { money = Format.money(data.money) }), 4)
		end,
		ascended = function(data)
			Kit.toast(Kit.t("Ascension {count}! You earned {brains} Brains", { count = data.count, brains = data.cerebros }), 6)
		end,
		travel_locked = function(data)
			Kit.toast(Kit.t("{name} opens at level {level}", { name = Kit.t(data.name), level = data.level }), 3)
		end,
		achievement = function(data)
			Kit.toast(Kit.t("Achievement: {name}! {description}", { name = Kit.t(data.name), description = Kit.t(data.description) }), 5)
		end,
		ability = function(data)
			Kit.toast(Kit.t(ABILITIES[data.ability] or "Watch out!"), 2)
		end,
		error = function(data)
			Kit.toast(Format.error(data.code), 3)
		end,
	}

	Net.on("notify", function(data)
		if type(data) ~= "table" or type(data.kind) ~= "string" then
			return
		end
		local handler = handlers[data.kind]
		if handler then
			handler(data)
		end
	end)

	Net.on("stash_claimed", function(data)
		Kit.toast(Kit.t("You collected the stash ({time} accumulated)", { time = Format.minutes(data.seconds) }), 3)
	end)
	Net.on("afk_result", function(data)
		if data.result == "wrong" then
			Kit.toast(Kit.t("That wasn't it: try again"), 2)
		elseif data.result == "fast" then
			Kit.toast(Kit.t("Too fast: new challenge"), 2)
		elseif data.result == "locked" then
			Kit.toast(Kit.t("Too many mistakes: wait a few minutes"), 3)
		end
	end)
end

return Alerts
