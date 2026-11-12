--[[
	Catalog · contenido y fórmulas del juego que comparten servidor y cliente (núcleo).
	Solo datos y funciones puras; los precios y valores salen de Config con Tuning.
	El servidor decide con esto; la UI lo usa para mostrar nombres, costos y descripciones.
]]

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Destinations = require(ReplicatedStorage.Shared.Destinations)
local Text = require(ReplicatedStorage.Shared.Text)
local Tuning = require(ReplicatedStorage.Shared.Tuning)

local Catalog = {}

export type UpgradeDef = { id: string, name: string, configKey: string, description: string, group: string }

-- Mejoras en el orden en que las muestra la tienda.
Catalog.upgrades = {
	{ id = "zapatillas", name = Text.mark("Sneakers"), configKey = "Zapatillas", group = "Travesuras", description = Text.mark("+1.5 speed per level") },
	{ id = "sigilo", name = Text.mark("Stealth"), configKey = "Sigilo", group = "Travesuras", description = Text.mark("−4% vision and noise per level") },
	{ id = "bolsillos", name = Text.mark("Pockets"), configKey = "Bolsillos", group = "Travesuras", description = Text.mark("More Loot capacity and less lost when arrested") },
	{ id = "manos", name = Text.mark("Quick Hands"), configKey = "Manos", group = "Travesuras", description = Text.mark("−4% minigame duration per level") },
	{ id = "fortachon", name = Text.mark("Muscleman"), configKey = "Fortachon", group = "Travesuras", description = Text.mark("+8% dash power per level") },
	{ id = "cinta", name = Text.mark("Treadmill"), configKey = "Cinta", group = "Sala", description = Text.mark("+2% AFK earnings per level") },
	{ id = "bateria", name = Text.mark("Battery"), configKey = "Bateria", group = "Sala", description = Text.mark("More time between check-ins") },
	{ id = "gimnasio", name = Text.mark("Gym"), configKey = "Gimnasio", group = "Sala", description = Text.mark("+8 min daily cap per level") },
} :: { UpgradeDef }

Catalog.upgradeById = {} :: { [string]: UpgradeDef }
for _, def in Catalog.upgrades do
	Catalog.upgradeById[def.id] = def
end

function Catalog.upgradeMaxLevel(id: string): number
	local def = Catalog.upgradeById[id]
	if def and Tuning.has(`Upgrades.{def.configKey}.MaxLevel`) then
		return Tuning.get(`Upgrades.{def.configKey}.MaxLevel`)
	end
	return Tuning.get("Upgrades.MaxLevel")
end

-- Costo de pasar a `nextLevel` (1 a MaxLevel): base × factor^(n−1).
function Catalog.upgradeCost(id: string, nextLevel: number): number
	local def = Catalog.upgradeById[id]
	local base = Tuning.get(`Upgrades.{def.configKey}.BaseCost`)
	local factor = if Tuning.has(`Upgrades.{def.configKey}.CostFactor`) then Tuning.get(`Upgrades.{def.configKey}.CostFactor`) else Tuning.get("Upgrades.CostFactor")
	return math.floor(base * factor ^ (nextLevel - 1) + 0.5)
end

export type ToolDef = { id: string, name: string, configKey: string, hotkey: Enum.KeyCode, description: string }

Catalog.tools = {
	{ id = "tarta", name = Text.mark("Pie"), configKey = "Tarta", hotkey = Enum.KeyCode.One, description = Text.mark("Stuns a cop for 2 s") },
	{ id = "banana", name = Text.mark("Banana"), configKey = "Banana", hotkey = Enum.KeyCode.Two, description = Text.mark("Trap: makes a cop slip for 3 s") },
	{ id = "humo", name = Text.mark("Confetti Bomb"), configKey = "Humo", hotkey = Enum.KeyCode.Three, description = Text.mark("Cops lose sight of you for 5 s") },
	{ id = "patineta", name = Text.mark("Turbo Skateboard"), configKey = "Patineta", hotkey = Enum.KeyCode.Four, description = Text.mark("+35% speed for 8 s") },
	{ id = "senuelo", name = Text.mark("Decoy"), configKey = "Senuelo", hotkey = Enum.KeyCode.Five, description = Text.mark("A dummy the cops chase for 6 s") },
} :: { ToolDef }

Catalog.toolById = {} :: { [string]: ToolDef }
for _, def in Catalog.tools do
	Catalog.toolById[def.id] = def
end

export type PerkDef = { id: string, name: string, configKey: string, description: string }

Catalog.perks = {
	{ id = "pies_de_rayo", name = Text.mark("Lightning Feet"), configKey = "PiesDeRayo", description = Text.mark("+1 speed per level") },
	{ id = "sigilo_innato", name = Text.mark("Natural Stealth"), configKey = "SigiloInnato", description = Text.mark("−3% detection per level") },
	{ id = "capital_inicial", name = Text.mark("Starting Capital"), configKey = "CapitalInicial", description = Text.mark("+$300 × level at the start of each run") },
	{ id = "sangre_fria", name = Text.mark("Cold Blood"), configKey = "SangreFria", description = Text.mark("+8% heat decay per level") },
} :: { PerkDef }

Catalog.perkById = {} :: { [string]: PerkDef }
for _, def in Catalog.perks do
	Catalog.perkById[def.id] = def
end

export type MischiefGame = {
	type: string, -- sequence | hold | mash | timing | memory | timbrazo
	count: number?, -- puntos de la secuencia, golpes del ritmo, largo de la memoria
	taps: number?,
	seconds: number?,
}
export type MischiefDef = {
	id: string, -- clave en Config.Mischief o Config.Coop
	zone: string, -- ZoneName de Levels.json
	name: string,
	game: MischiefGame,
	coop: boolean?,
	tag: string?, -- estadística que sube (por ejemplo murals_painted)
}

Catalog.mischiefs = {
	{ id = "Graffiti", zone = "mischief_graffiti", name = Text.mark("Graffiti"), game = { type = "sequence", count = 6 }, tag = "murals_painted" },
	{ id = "Timbrazo", zone = "mischief_timbrazo", name = Text.mark("Ding-Dong Dash"), game = { type = "timbrazo" } },
	{ id = "Hidrante", zone = "mischief_hidrante", name = Text.mark("Fire Hydrant"), game = { type = "hold", seconds = 8 } },
	{ id = "Carrito", zone = "mischief_carrito", name = Text.mark("Cart Swipe"), game = { type = "timing", count = 3 } },
	{ id = "Castillo", zone = "mischief_castillo", name = Text.mark("Sandcastle"), game = { type = "mash", taps = 14 } },
	{ id = "Sombrillas", zone = "mischief_sombrillas", name = Text.mark("Flying Umbrellas"), game = { type = "sequence", count = 4 } },
	{ id = "Bocinas", zone = "mischief_bocinas", name = Text.mark("Horn Concert"), game = { type = "timing", count = 4 } },
	{ id = "Semaforos", zone = "mischief_semaforos", name = Text.mark("Crazy Traffic Lights"), game = { type = "memory", count = 4 } },
	{ id = "Cajero", zone = "mischief_cajero", name = Text.mark("Glitchy ATM"), game = { type = "mash", taps = 18 } },
	{ id = "Estatua", zone = "mischief_estatua", name = Text.mark("Mustache Statue"), game = { type = "timing", count = 5 } },
	{ id = "Contenedor", zone = "mischief_contenedor", name = Text.mark("Mystery Dumpster"), game = { type = "memory", count = 3 } },
	{ id = "MuralGigante", zone = "coop_mural", name = Text.mark("Giant Mural"), game = { type = "sequence", count = 8 }, coop = true, tag = "murals_painted" },
	{ id = "Sinfonia", zone = "coop_sinfonia", name = Text.mark("Horn Symphony"), game = { type = "timing", count = 6 }, coop = true },
	{ id = "CajaFuerte", zone = "coop_cajafuerte", name = Text.mark("Cheese Vault"), game = { type = "hold", seconds = 12 }, coop = true },
} :: { MischiefDef }

Catalog.mischiefByZone = {} :: { [string]: MischiefDef }
Catalog.mischiefById = {} :: { [string]: MischiefDef }
for _, def in Catalog.mischiefs do
	Catalog.mischiefByZone[def.zone] = def
	Catalog.mischiefById[def.id] = def
end
-- El primer muro del tutorial (cerca del spawn de barrio-papa) es un graffiti normal: sin esto no tenía prompt.
Catalog.mischiefByZone.tutorial_graffiti = Catalog.mischiefById.Graffiti

-- Valores de una travesura (individual en Config.Mischief, de banda en Config.Coop).
function Catalog.mischiefConfig(def: MischiefDef): { [string]: number }
	return Tuning.get(`{if def.coop then "Coop" else "Mischief"}.{def.id}`)
end

-- XP para pasar del nivel n al n+1: 30 × n^1,4 redondeado a 5.
function Catalog.xpToNext(level: number): number
	return math.max(5, math.floor(Tuning.get("Progress.XpBase") * level ^ Tuning.get("Progress.XpExponent") / 5 + 0.5) * 5)
end

-- Techo de estrellas para un nivel de jugador.
function Catalog.starCap(level: number): number
	local cap = 1
	for _, entry in Tuning.get("Heat.StarCapByLevel") do
		if level >= entry[1] then
			cap = entry[2]
		end
	end
	return cap
end

-- Bono de Ascensión (aditivo) tras `count` Ascensiones: +50 % hasta la 6ª, +25 % después.
function Catalog.ascensionBonus(count: number): number
	local early = math.min(count, Tuning.get("Ascension.EarlyCount"))
	local late = math.max(0, count - Tuning.get("Ascension.EarlyCount"))
	return early * Tuning.get("Ascension.BonusEarly") + late * Tuning.get("Ascension.BonusLate")
end

-- Cuota de Ascensión que se paga al ascender por vez número count+1.
function Catalog.ascensionFee(count: number): number
	return math.floor(Tuning.get("Ascension.FeeBase") * Tuning.get("Ascension.FeeGrowth") ^ count + 0.5)
end

-- XP media por minuto en el modelo de diseño (100 + 14 × nivel).
function Catalog.xpPerMinute(level: number): number
	return 100 + 14 * level
end

-- Ingreso medio por minuto en el modelo de diseño (para recompensas medidas en minutos).
function Catalog.incomePerMinute(level: number): number
	return Tuning.get("Economy.IncomeBase") + Tuning.get("Economy.IncomePerLevel") * level
end

-- Misiones diarias (el servidor sortea Daily.QuestCount) y el cartel semanal.
Catalog.dailyQuests = {
	{ id = "pinta_muros", text = Text.mark("Paint 3 walls"), stat = "murals_painted", goal = 3 },
	{ id = "escapa_3", text = Text.mark("Escape with 3 stars or more"), stat = "escapes_3star", goal = 1 },
	{ id = "derriba_5", text = Text.mark("Knock down 5 cops"), stat = "cop_knockdowns", goal = 5 },
	{ id = "travesuras_8", text = Text.mark("Pull off 8 pranks"), stat = "mischief_total", goal = 8 },
	{ id = "deposita_3", text = Text.mark("Deposit your Loot 3 times"), stat = "deposits", goal = 3 },
	{ id = "banda_2", text = Text.mark("Pull off 2 band pranks"), stat = "band_mischiefs", goal = 2 },
}
Catalog.dailyById = {} :: { [string]: { id: string, text: string, stat: string, goal: number } }
for _, quest in Catalog.dailyQuests do
	Catalog.dailyById[quest.id] = quest
end
Catalog.weeklyQuest = { id = "se_busca", text = Text.mark("Most Wanted: reach 5 stars 3 times"), stat = "stars5_reached", goal = 3 }

-- Cosméticos: slot, precio en Dinero (0 = no se compra con Dinero) y de dónde salen.
Catalog.cosmetics = {
	{ id = "skin_gorra", name = Text.mark("Crooked Cap"), slot = "skin", cost = 500, source = "shop" },
	{ id = "skin_capa", name = Text.mark("Prankster Cape"), slot = "skin", cost = 3000, source = "shop" },
	{ id = "aura_confeti", name = Text.mark("Confetti Aura"), slot = "aura", cost = 1500, source = "shop" },
	{ id = "aura_vip", name = Text.mark("Brainrot VIP Aura"), slot = "aura", cost = 0, source = "gamepass" },
	{ id = "estela_arcoiris", name = Text.mark("Rainbow Trail"), slot = "trail", cost = 5000, source = "shop" },
	{ id = "cinta_dorada", name = Text.mark("Golden Headband"), slot = "cinta", cost = 2000, source = "shop" },
	{ id = "cinta_neon", name = Text.mark("Neon Headband"), slot = "cinta", cost = 5000, source = "shop" },
}
local BADGE_NAME = Text.mark("Ascension Badge {index}") -- la UI lo muestra con Kit.t(name, nameArgs)
for index = 1, 10 do
	table.insert(Catalog.cosmetics, { id = `badge_asc_{index}`, name = BADGE_NAME, nameArgs = { index = index }, slot = "badge", cost = 0, source = "level" })
end
Catalog.cosmeticById = {} :: { [string]: { id: string, name: string, nameArgs: { [string]: any }?, slot: string, cost: number, source: string } }
for _, cosmetic in Catalog.cosmetics do
	Catalog.cosmeticById[cosmetic.id] = cosmetic
end

-- Vista de los destinos por id de nivel (la usa el HUD para el nombre del lugar). Los datos
-- viven en Destinations: el nivel de acceso es el minLevel de cada destino.
Catalog.districts = {} :: { [string]: { name: string, level: number, lighting: string } }
for _, destination in Destinations.list do
	Catalog.districts[destination.levelId] = { name = destination.name, level = destination.minLevel, lighting = destination.lighting }
end

export type AchievementDef = { id: string, name: string, description: string, metric: string, goal: number }

-- Logros. No se guardan: se calculan de contadores que ya se guardan (Stats, nivel más alto,
-- Ascensiones, álbum). `metric` es "stat:<contador>" o una de: level, ascensions, album.
-- El nivel cuenta el más alto alcanzado, así que la Ascensión no los quita.
Catalog.achievements = {
	{ id = "first_prank", name = Text.mark("First Prank"), description = Text.mark("Complete a prank"), metric = "stat:mischief_total", goal = 1 },
	{ id = "prankster", name = Text.mark("Prankster"), description = Text.mark("Complete 25 pranks"), metric = "stat:mischief_total", goal = 25 },
	{ id = "chaos_master", name = Text.mark("Chaos Master"), description = Text.mark("Complete 250 pranks"), metric = "stat:mischief_total", goal = 250 },
	{ id = "street_artist", name = Text.mark("Street Artist"), description = Text.mark("Paint 10 murals"), metric = "stat:murals_painted", goal = 10 },
	{ id = "collector", name = Text.mark("Collector"), description = Text.mark("Unlock 15 album designs"), metric = "album", goal = 15 },
	{ id = "slippery", name = Text.mark("Slippery"), description = Text.mark("Escape the cops 5 times"), metric = "stat:escapes", goal = 5 },
	{ id = "elite_runner", name = Text.mark("Elite Fugitive"), description = Text.mark("Escape 3 times with 3 stars or more"), metric = "stat:escapes_3star", goal = 3 },
	{ id = "most_wanted", name = Text.mark("Most Wanted"), description = Text.mark("Reach 5 stars"), metric = "stat:stars5_reached", goal = 1 },
	{ id = "regular", name = Text.mark("Regular Customer"), description = Text.mark("Get arrested 10 times"), metric = "stat:arrests", goal = 10 },
	{ id = "cop_bowler", name = Text.mark("Cop Bowler"), description = Text.mark("Knock down 25 cops"), metric = "stat:cop_knockdowns", goal = 25 },
	{ id = "saver", name = Text.mark("Saver"), description = Text.mark("Deposit your Loot 20 times"), metric = "stat:deposits", goal = 20 },
	{ id = "accomplice", name = Text.mark("Accomplice"), description = Text.mark("Pull off 5 band pranks"), metric = "stat:band_mischiefs", goal = 5 },
	{ id = "band_hero", name = Text.mark("Band Hero"), description = Text.mark("Rescue 3 arrested bandmates"), metric = "stat:band_rescues", goal = 3 },
	{ id = "boss_hunter", name = Text.mark("Boss Hunter"), description = Text.mark("Defeat Commissioner Bigbrain"), metric = "stat:comisario_defeated", goal = 1 },
	{ id = "level_10", name = Text.mark("Warming Up"), description = Text.mark("Reach level 10"), metric = "level", goal = 10 },
	{ id = "level_25", name = Text.mark("Now You're Running"), description = Text.mark("Reach level 25"), metric = "level", goal = 25 },
	{ id = "level_50", name = Text.mark("Neighborhood Legend"), description = Text.mark("Reach level 50"), metric = "level", goal = 50 },
	{ id = "reborn", name = Text.mark("Reborn"), description = Text.mark("Make your first Ascension"), metric = "ascensions", goal = 1 },
	{ id = "ascended_5", name = Text.mark("Supreme Brain"), description = Text.mark("Make 5 Ascensions"), metric = "ascensions", goal = 5 },
} :: { AchievementDef }

Catalog.achievementById = {} :: { [string]: AchievementDef }
for _, achievement in Catalog.achievements do
	Catalog.achievementById[achievement.id] = achievement
end

-- Pasos del funnel de onboarding (nombres estables del GDD).
Catalog.onboarding = {
	{ step = 1, name = "joined" },
	{ step = 2, name = "first_mischief" },
	{ step = 3, name = "first_star" },
	{ step = 4, name = "first_escape" },
	{ step = 5, name = "first_deposit" },
	{ step = 6, name = "first_upgrade" },
	{ step = 7, name = "first_level_up" },
}

return Catalog
