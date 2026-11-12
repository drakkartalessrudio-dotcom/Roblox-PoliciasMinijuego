--[[
	Shop: la tienda de la Guarida. Pestañas: Mejoras, Herramientas, Cosméticos y Robux.

	Solo muestra lo que decide el servidor (atributos Up_<id>, Tool_<id>, Owns_<id>,
	Equipped_<slot>, Pass_<key>, Dinero y Level) y envía intenciones (`buy_upgrade`,
	`buy_tool`, `buy_cosmetic`, `equip_cosmetic`, `unequip_cosmetic`, `shop_pass`,
	`shop_product`). El servidor valida que esté en una Guarida, el nivel y los fondos.

	El precio en Robux no se muestra aquí: lo muestra el aviso nativo de Roblox al comprar,
	con el precio regional del jugador. Las ofertas sin ID cargado salen como "Disponible
	pronto".
]]

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Catalog = require(Shared:WaitForChild("Catalog"))
local Net = require(Shared:WaitForChild("Net"))
local Text = require(Shared:WaitForChild("Text"))
local Tuning = require(Shared:WaitForChild("Tuning"))
local Format = require(script.Parent.Parent:WaitForChild("Format"))

local Shop = {}

local CELL = Vector2.new(190, 200)
local GRID_HEIGHT = 330

local PASSES = {
	{ key = "money2x", name = Text.mark("Cash ×2"), description = Text.mark("+100% to the Cash bonus (adds up, doesn't multiply)") },
	{ key = "aura_vip", name = Text.mark("Brainrot VIP Aura"), description = Text.mark("Exclusive aura and name color") },
	{ key = "stash_extended", name = Text.mark("Extended Stash"), description = Text.mark("The stash builds up to 240 min") },
	{ key = "phone", name = Text.mark("Hideout Phone"), description = Text.mark("Deposit from anywhere when you're not wanted") },
}
local PRODUCTS = {
	{ key = "pack_small", name = Text.mark("Small Pack"), description = Text.mark("Cash for ≈ 30 min of play") },
	{ key = "pack_medium", name = Text.mark("Medium Pack"), description = Text.mark("Cash for ≈ 2 h of play") },
	{ key = "pack_large", name = Text.mark("Large Pack"), description = Text.mark("Cash for ≈ 8 h of play") },
	{ key = "soborno", name = Text.mark("Bribe"), description = Text.mark("Removes all your stars instantly") },
}

-- Nombres de los espacios de cosméticos.
local SLOTS = {
	skin = Text.mark("Skin"),
	aura = Text.mark("Aura"),
	trail = Text.mark("Trail"),
	badge = Text.mark("Badge"),
	cinta = Text.mark("Headband"),
}

type Entry = { button: TextButton, status: TextLabel, update: () -> () }

function Shop.mount(Kit: any)
	local player = Players.LocalPlayer
	local modal = Kit.modal(Kit.t("Shop"))
	Kit.label({ text = Kit.t("Purchases with Cash are made at a Hideout"), kind = "label", color = "textMuted", parent = modal.content, size = UDim2.fromOffset(560, 24) })
	local tabs = Kit.tabs(modal.content, { "Upgrades", "Tools", "Cosmetics", "Robux" })

	local entries: { Entry } = {}

	local function number(attribute: string): number
		local value = player:GetAttribute(attribute)
		return if type(value) == "number" then value else 0
	end

	local function card(grid: Instance, order: number, name: string, description: string, nameArgs: { [string]: any }?): (TextLabel, TextButton)
		local frame = Kit.card(grid, order)
		Kit.label({ text = Kit.t(name, nameArgs), kind = "label", parent = frame, size = UDim2.new(1, 0, 0, 24) })
		Kit.label({ text = Kit.t(description), kind = "body", color = "textMuted", parent = frame, size = UDim2.new(1, 0, 0, 56) })
		local status = Kit.label({ text = "", kind = "number", color = "reward", parent = frame, size = UDim2.new(1, 0, 0, 24) })
		local button = Kit.button({ text = "…", variant = "primary", parent = frame, onActivated = function() end })
		button.Size = UDim2.new(1, 0, 0, 44)
		return status, button
	end

	-- Cada botón tiene una acción que cambia según el estado; solo se ejecuta si está habilitada.
	local handlers: { [TextButton]: () -> () } = {}

	local function setAction(button: TextButton, text: string, enabled: boolean, onActivated: () -> ())
		button.Text = text
		button.BackgroundTransparency = if enabled then 0 else 0.55
		if enabled then
			handlers[button] = onActivated
		else
			handlers[button] = nil
		end
	end

	local function connectAction(button: TextButton)
		button.Activated:Connect(function()
			local handler = handlers[button]
			if handler then
				handler()
			end
		end)
	end

	-- Mejoras.
	local upgradesGrid = Kit.grid(tabs.pages["Upgrades"], CELL, GRID_HEIGHT)
	for index, def in Catalog.upgrades do
		local status, button = card(upgradesGrid, index, def.name, def.description)
		connectAction(button)
		table.insert(entries, {
			button = button,
			status = status,
			update = function()
				local level = number(`Up_{def.id}`)
				local max = Catalog.upgradeMaxLevel(def.id)
				status.Text = Kit.t("Level {level}/{max}", { level = level, max = max })
				if level >= max then
					setAction(button, Kit.t("Max"), false, function() end)
				elseif def.group == "Sala" and number("Level") < Tuning.get("Afk.UnlockLevel") then
					setAction(button, Kit.t("From level {level}", { level = Tuning.get("Afk.UnlockLevel") }), false, function() end)
				else
					local cost = Catalog.upgradeCost(def.id, level + 1)
					setAction(button, Kit.t("Buy {cost}", { cost = Format.money(cost) }), number("Dinero") >= cost, function()
						Net.send("buy_upgrade", { id = def.id })
					end)
				end
			end,
		})
	end

	-- Herramientas.
	local toolsGrid = Kit.grid(tabs.pages["Tools"], CELL, GRID_HEIGHT)
	for index, def in Catalog.tools do
		local status, button = card(toolsGrid, index, def.name, def.description)
		connectAction(button)
		table.insert(entries, {
			button = button,
			status = status,
			update = function()
				local requiredLevel = Tuning.get(`Tools.{def.configKey}.Level`)
				local cost = Tuning.get(`Tools.{def.configKey}.Cost`)
				if player:GetAttribute(`Tool_{def.id}`) == true then
					status.Text = Kit.t("Owned")
					setAction(button, Kit.t("Use ({key})", { key = def.hotkey.Name }), false, function() end)
				elseif number("Level") < requiredLevel then
					status.Text = Kit.t("Level {level}", { level = requiredLevel })
					setAction(button, Kit.t("Locked"), false, function() end)
				else
					status.Text = Format.money(cost)
					setAction(button, Kit.t("Buy"), number("Dinero") >= cost, function()
						Net.send("buy_tool", { id = def.id })
					end)
				end
			end,
		})
	end

	-- Cosméticos.
	local cosmeticsGrid = Kit.grid(tabs.pages["Cosmetics"], CELL, GRID_HEIGHT)
	for index, def in Catalog.cosmetics do
		local status, button = card(cosmeticsGrid, index, def.name, Kit.t("Slot: {slot}", { slot = Kit.t(SLOTS[def.slot] or def.slot) }), def.nameArgs)
		connectAction(button)
		table.insert(entries, {
			button = button,
			status = status,
			update = function()
				if player:GetAttribute(`Owns_{def.id}`) == true then
					if player:GetAttribute(`Equipped_{def.slot}`) == def.id then
						status.Text = Kit.t("Equipped")
						setAction(button, Kit.t("Remove"), true, function()
							Net.send("unequip_cosmetic", { slot = def.slot })
						end)
					else
						status.Text = Kit.t("Owned")
						setAction(button, Kit.t("Equip"), true, function()
							Net.send("equip_cosmetic", { id = def.id })
						end)
					end
				elseif def.source == "shop" then
					status.Text = Format.money(def.cost)
					setAction(button, Kit.t("Buy"), number("Dinero") >= def.cost, function()
						Net.send("buy_cosmetic", { id = def.id })
					end)
				elseif def.source == "gamepass" then
					status.Text = Kit.t("With the VIP pass")
					setAction(button, Kit.t("See passes"), true, function()
						tabs:select("Robux")
					end)
				else
					status.Text = Kit.t("With Ascension")
					setAction(button, Kit.t("Locked"), false, function() end)
				end
			end,
		})
	end

	-- Robux: pases y productos. Las ofertas sin ID dicen "Disponible pronto".
	local robuxGrid = Kit.grid(tabs.pages["Robux"], CELL, GRID_HEIGHT)
	local order = 0
	for _, offer in PASSES do
		order += 1
		local status, button = card(robuxGrid, order, offer.name, offer.description)
		connectAction(button)
		table.insert(entries, {
			button = button,
			status = status,
			update = function()
				if player:GetAttribute(`Pass_{offer.key}`) == true then
					status.Text = Kit.t("You already have it")
					setAction(button, Kit.t("Purchased"), false, function() end)
				else
					status.Text = Kit.t("Permanent pass")
					setAction(button, Kit.t("Buy"), true, function()
						Net.send("shop_pass", { key = offer.key })
					end)
				end
			end,
		})
	end
	for _, offer in PRODUCTS do
		order += 1
		local status, button = card(robuxGrid, order, offer.name, offer.description)
		connectAction(button)
		table.insert(entries, {
			button = button,
			status = status,
			update = function()
				status.Text = Kit.t("Repeatable")
				setAction(button, Kit.t("Buy"), number("Level") >= 1, function()
					Net.send("shop_product", { key = offer.key })
				end)
			end,
		})
	end
	Kit.status(tabs.pages["Robux"], "unavailable", Kit.t("The price is shown at checkout. Offers not yet set up say \"Coming soon\"."))

	local dirty = false
	local function refresh()
		dirty = false
		for _, entry in entries do
			entry.update()
		end
	end
	player.AttributeChanged:Connect(function()
		if not dirty then
			dirty = true
			task.defer(refresh)
		end
	end)
	refresh()
	Kit.bindLocale(refresh)

	Kit.button({
		text = Kit.t("Shop"),
		variant = "secondary",
		binding = { keyboard = Enum.KeyCode.B, gamepad = Enum.KeyCode.ButtonY },
		parent = Kit.slot("left"),
		onActivated = function()
			refresh()
			modal:open()
		end,
	})
end

return Shop
