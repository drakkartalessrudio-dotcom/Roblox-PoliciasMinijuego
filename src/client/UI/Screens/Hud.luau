--[[
	Hud: lo que importa en cada momento, en los bordes de la pantalla. Es dinámico: solo
	muestra lo que sirve en el contexto del jugador.

	  top      Búsqueda (solo con ≥ 1 estrella): ★ ganadas y ☆ por ganar, y el estado
	  right    Nivel y XP (en calma) y, debajo, Dinero, Botín y Cerebros (en persecución, solo
	           el Botín: es lo que se arriesga)
	  bottom   pista del tutorial para quien empieza (en pantallas bajas, arriba)

	Dos contextos:
	  calma         sin estrellas: nivel, saldos y, si toca, la pista del tutorial
	  persecución   con estrellas o buscado: el panel de Búsqueda y solo el Botín

	En pantallas bajas (celular en horizontal, Kit.bindCompact) todo se achica y la pista
	sube al slot top, porque abajo están los controles táctiles.

	Solo presenta el estado que publica el servidor en atributos del jugador (Stars,
	WantedState, Spotted, Hide*, Level, Xp, XpNeeded, Dinero, Botin, BotinCap, Cerebros,
	District y TutorialStep; ver "Estado para la UI" en el GDD).
]]

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Catalog = require(Shared:WaitForChild("Catalog"))
local Style = require(Shared:WaitForChild("Style"))
local Format = require(script.Parent.Parent:WaitForChild("Format"))

local Hud = {}

local MAX_STARS = 6
local FADE_SECONDS = 0.18

local function number(value: any): number
	return if type(value) == "number" then value else 0
end

-- Grupo que aparece y desaparece con un fundido (inmediato con movimiento reducido).
-- Devuelve el grupo y la función para mostrarlo u ocultarlo.
local function fadingGroup(parent: Instance, order: number): (CanvasGroup, (shown: boolean) -> ())
	local group = Instance.new("CanvasGroup")
	group.BackgroundTransparency = 1
	group.AutomaticSize = Enum.AutomaticSize.XY
	group.Size = UDim2.fromOffset(0, 0)
	group.LayoutOrder = order
	group.GroupTransparency = 1
	group.Visible = false
	-- El borde de los paneles se dibuja hacia afuera: sin este margen el grupo lo recortaría.
	local margin = Instance.new("UIPadding")
	local edge = UDim.new(0, Style.metric("strokeThickness") + 2)
	margin.PaddingLeft, margin.PaddingRight, margin.PaddingTop, margin.PaddingBottom = edge, edge, edge, edge
	margin.Parent = group
	group.Parent = parent

	local current = false
	local function setShown(shown: boolean)
		if shown == current then
			return
		end
		current = shown
		if GuiService.ReducedMotionEnabled then
			group.GroupTransparency = if shown then 0 else 1
			group.Visible = shown
			return
		end
		if shown then
			group.Visible = true
		end
		local tween = TweenService:Create(group, TweenInfo.new(FADE_SECONDS), { GroupTransparency = if shown then 0 else 1 })
		tween:Play()
		if not shown then
			tween.Completed:Once(function()
				if not current then
					group.Visible = false
				end
			end)
		end
	end
	return group, setShown
end

-- Barra fina de progreso: devuelve el fondo y el relleno.
local function progressBar(parent: Instance, fillColor: string): (Frame, Frame)
	local back = Instance.new("Frame")
	back.Name = "Bar"
	back.BackgroundColor3 = Style.color("panelAlt")
	back.BorderSizePixel = 0
	back.Parent = parent
	local fill = Instance.new("Frame")
	fill.Name = "Fill"
	fill.BackgroundColor3 = Style.color(fillColor)
	fill.BorderSizePixel = 0
	fill.Size = UDim2.fromScale(0, 1)
	fill.Parent = back
	for _, bar in { back, fill } do
		local corner = Instance.new("UICorner")
		corner.CornerRadius = UDim.new(0.5, 0)
		corner.Parent = bar
	end
	return back, fill
end

function Hud.mount(Kit: any)
	local player = Players.LocalPlayer

	-- Pistas del tutorial. Los textos son literales dentro de Kit.t para que sync_strings.py los lea;
	-- en el celular se pide tocar el aviso en vez de pulsar una tecla.
	local function touchOnly(): boolean
		return UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
	end
	local function hintFor(step: string?, district: any, plotId: any): string?
		local inTutorial = type(step) == "string" and step ~= ""
		if district == "lobby" then
			if inTutorial then
				return Kit.t("You're in The Hideout, the safe zone. Enter the yellow portal (Potato Hood) to start your pranks.")
			elseif plotId == "" then
				return if touchOnly()
					then Kit.t("Claim a free plot: walk to a pedestal and tap the prompt. The Hideout button opens travel, achievements and players.")
					else Kit.t("Claim a free plot: walk to a pedestal and press E. Press H to open The Hideout (travel, achievements and players).")
			end
			return nil
		elseif inTutorial then
			if step == "graffiti" then
				return if touchOnly()
					then Kit.t("Walk up to the glowing wall and tap the prompt to paint.")
					else Kit.t("Walk up to the glowing wall and press E to paint.")
			elseif step == "escape" then
				return Kit.t("A cop saw you! Run: the Potato is slower than you. Hide in the highlighted bush.")
			elseif step == "deposit" then
				return Kit.t("Go back to a Hideout (cyan zone) and hold the prompt to deposit your Loot.")
			elseif step == "upgrade" then
				return Kit.t("Open the Shop and buy your first Sneakers to run faster.")
			end
		end
		return nil
	end

	-- Tamaños de cada elemento en pantalla normal y en pantalla baja.
	local sized: { { object: GuiObject, normal: UDim2, compact: UDim2 } } = {}
	local function track<T>(object: T, normal: UDim2, compact: UDim2): T
		local gui = object :: any
		gui.Size = normal
		table.insert(sized, { object = gui, normal = normal, compact = compact })
		return object
	end

	-- ── Búsqueda (top): solo existe con estrellas ───────────────────────────────────────────
	local wantedGroup, showWanted = fadingGroup(Kit.slot("top"), 1)
	wantedGroup.Name = "Wanted"
	local wanted = Kit.panel(wantedGroup)
	local wantedStroke = wanted:FindFirstChildOfClass("UIStroke")
	if wantedStroke then
		wantedStroke.Color = Style.color("hazard")
		wantedStroke.Thickness = Style.metric("strokeThickness") + 1
	end
	local starLabel = track(
		Kit.label({ text = "", kind = "heading", color = "hazard", parent = wanted }),
		UDim2.fromOffset(260, 40),
		UDim2.fromOffset(170, 28)
	)
	local stateLabel = track(
		Kit.label({ text = "", kind = "label", color = "textMuted", parent = wanted }),
		UDim2.fromOffset(260, 22),
		UDim2.fromOffset(170, 34)
	)

	-- ── Derecha: nivel y saldos, en dos tarjetas separadas ─────────────────────────────────
	local levelGroup, showLevel = fadingGroup(Kit.slot("right"), 1)
	levelGroup.Name = "Progress"
	local levelCard = Kit.panel(levelGroup)
	local levelLabel = track(
		Kit.label({ text = Kit.t("Level {level}", { level = 1 }), kind = "number", parent = levelCard }),
		UDim2.fromOffset(190, 28),
		UDim2.fromOffset(150, 24)
	)
	local xpBack, xpFill = progressBar(levelCard, "accent")
	track(xpBack, UDim2.fromOffset(190, 8), UDim2.fromOffset(150, 6))
	local xpLabel = track(
		Kit.label({ text = "", kind = "label", color = "textMuted", parent = levelCard }),
		UDim2.fromOffset(190, 20),
		UDim2.fromOffset(150, 18)
	)
	local districtLabel = track(
		Kit.label({ text = "", kind = "label", color = "textMuted", parent = levelCard }),
		UDim2.fromOffset(190, 20),
		UDim2.fromOffset(150, 18)
	)

	local stats = Kit.panel(Kit.slot("right"))
	stats.Name = "Stats"
	stats.LayoutOrder = 2
	local moneyLabel = track(
		Kit.label({ text = "$0", kind = "number", color = "reward", parent = stats }),
		UDim2.fromOffset(190, 30),
		UDim2.fromOffset(150, 24)
	)
	local lootLabel = track(
		Kit.label({ text = Kit.t("Loot {loot}/{cap}", { loot = 0, cap = 0 }), kind = "number", parent = stats }),
		UDim2.fromOffset(190, 28),
		UDim2.fromOffset(150, 24)
	)
	local lootBack, lootFill = progressBar(stats, "accent")
	track(lootBack, UDim2.fromOffset(190, 8), UDim2.fromOffset(150, 6))
	local brainsLabel = track(
		Kit.label({ text = "🧠 0", kind = "label", color = "reward", parent = stats }),
		UDim2.fromOffset(190, 24),
		UDim2.fromOffset(150, 20)
	)

	-- ── Contexto: calma o persecución ──────────────────────────────────────────────────────
	local chasing = false

	-- ── Pista del tutorial ─────────────────────────────────────────────────────────────────
	local hintPanel = Kit.panel(Kit.slot("bottom"))
	hintPanel.Name = "Hint"
	hintPanel.LayoutOrder = 2
	hintPanel.Visible = false
	local hintLabel = track(
		Kit.label({ text = "", kind = "body", parent = hintPanel }),
		UDim2.fromOffset(420, 52),
		UDim2.fromOffset(190, 84)
	)
	local function renderHint()
		local step = player:GetAttribute("TutorialStep")
		local text = hintFor(step, player:GetAttribute("District"), player:GetAttribute("PlotId"))
		-- En persecución solo cuenta la pista de cómo escapar.
		if chasing and step ~= "escape" then
			text = nil
		end
		hintPanel.Visible = text ~= nil
		hintLabel.Text = text or ""
	end

	local function renderContext()
		local count = number(player:GetAttribute("Stars"))
		local state = player:GetAttribute("WantedState")
		chasing = count > 0 or state == "seen" or state == "searching"
		showWanted(chasing)
		showLevel(not chasing)
		moneyLabel.Visible = not chasing
		brainsLabel.Visible = not chasing and number(player:GetAttribute("Cerebros")) > 0
		renderHint()
	end

	local lastStars = 0
	local function renderStars()
		local count = math.clamp(number(player:GetAttribute("Stars")), 0, MAX_STARS)
		local state = player:GetAttribute("WantedState")
		-- ★ las que tiene y ☆ las que faltan, para ver cuánto falta para el máximo; el panel entero se oculta sin estrellas.
		starLabel.Text = string.rep("★", count) .. string.rep("☆", MAX_STARS - count)
		starLabel.Visible = count > 0
		if count > lastStars and not GuiService.ReducedMotionEnabled then
			starLabel.TextColor3 = Style.color("text")
			TweenService:Create(starLabel, TweenInfo.new(0.5), { TextColor3 = Style.color("hazard") }):Play()
		end
		lastStars = count
		-- Escondites (Game/Hiding): a salvo, quemado (te vieron entrar o te descubrieron) o sin sitio.
		local hideState = player:GetAttribute("HideState")
		local hideKind = player:GetAttribute("HideKind")
		local hideLeft = player:GetAttribute("HideLeft")
		local hideText = ""
		if player:GetAttribute("Hidden") == true then
			hideText = if player:GetAttribute("HideMoving") == true then Kit.t("Hidden · don't move!") else Kit.t("Hidden · stay still")
			if hideKind == "container" and type(hideLeft) == "number" and hideLeft > 0 then
				hideText ..= ` · {hideLeft} s`
			end
		elseif hideState == "burned" and count > 0 then
			hideText = Kit.t("You were seen! This hiding spot is no longer safe")
		elseif hideState == "full" and count > 0 then
			hideText = Kit.t("Hiding spot full")
		end
		-- "Te están viendo" solo con un policía mirándote de verdad; el estado "seen" sigue unos segundos después.
		local text = if hideText ~= "" then hideText
			elseif player:GetAttribute("Spotted") == true then Kit.t("They're watching you!")
			elseif state == "seen" or state == "searching" then Kit.t("They're looking for you… find a hiding spot")
			else ""
		stateLabel.Text = text
		stateLabel.Visible = text ~= ""
		renderContext()
	end
	Kit.bindAttribute(player, "Stars", renderStars)
	Kit.bindAttribute(player, "WantedState", renderStars)
	Kit.bindAttribute(player, "Spotted", renderStars)
	for _, name in { "Hidden", "HideState", "HideKind", "HideLeft", "HideMoving" } do
		Kit.bindAttribute(player, name, renderStars)
	end

	-- Las estrellas parpadean mientras te buscan (salvo con movimiento reducido).
	task.spawn(function()
		while true do
			task.wait(0.4)
			if player:GetAttribute("WantedState") == "searching" and not GuiService.ReducedMotionEnabled then
				starLabel.TextTransparency = if starLabel.TextTransparency > 0.2 then 0 else 0.6
			else
				starLabel.TextTransparency = 0
			end
		end
	end)

	-- ── Nivel ──────────────────────────────────────────────────────────────────────────────
	local function renderLevel()
		local level = player:GetAttribute("Level")
		local xp = player:GetAttribute("Xp")
		local needed = player:GetAttribute("XpNeeded")
		if type(level) ~= "number" then
			levelLabel.Text = Kit.t("Loading…")
			xpLabel.Text = ""
			return
		end
		levelLabel.Text = Kit.t("Level {level}", { level = level })
		if type(needed) == "number" and needed > 0 and type(xp) == "number" then
			xpLabel.Text = `{Format.number(xp)}/{Format.number(needed)} XP`
			xpFill.Size = UDim2.fromScale(math.clamp(xp / needed, 0, 1), 1)
		else
			xpLabel.Text = Kit.t("Max level")
			xpFill.Size = UDim2.fromScale(1, 1)
		end
	end
	for _, attribute in { "Level", "Xp", "XpNeeded" } do
		Kit.bindAttribute(player, attribute, renderLevel)
	end
	local compactMode = false
	local function renderDistrict()
		local value = player:GetAttribute("District")
		local district = if type(value) == "string" then Catalog.districts[value] else nil
		districtLabel.Text = if district then Kit.t(district.name) else ""
		districtLabel.Visible = districtLabel.Text ~= "" and not compactMode
	end
	Kit.bindAttribute(player, "District", renderDistrict)

	-- ── Saldos ─────────────────────────────────────────────────────────────────────────────
	Kit.bindAttribute(player, "Dinero", function(value)
		moneyLabel.Text = Format.money(number(value))
	end)
	Kit.bindAttribute(player, "Cerebros", function(value)
		brainsLabel.Text = `🧠 {Format.number(number(value))}`
		brainsLabel.Visible = not chasing and number(value) > 0
	end)
	local function renderLoot()
		local loot = number(player:GetAttribute("Botin"))
		local cap = number(player:GetAttribute("BotinCap"))
		lootLabel.Text = Kit.t("Loot {loot}/{cap}", { loot = Format.number(loot), cap = Format.number(cap) })
		local full = cap > 0 and loot >= cap
		lootLabel.TextColor3 = Style.color(if full then "danger" else "text")
		lootFill.BackgroundColor3 = Style.color(if full then "danger" else "accent")
		lootFill.Size = UDim2.fromScale(if cap > 0 then math.clamp(loot / cap, 0, 1) else 0, 1)
	end
	Kit.bindAttribute(player, "Botin", renderLoot)
	Kit.bindAttribute(player, "BotinCap", renderLoot)

	for _, attribute in { "TutorialStep", "District", "PlotId" } do
		Kit.bindAttribute(player, attribute, function()
			renderHint()
		end)
	end


	-- Un cambio de idioma vuelve a poner todos los textos.
	Kit.bindLocale(function()
		renderStars()
		renderLevel()
		renderLoot()
		renderDistrict()
		renderHint()
	end)

	-- ── Pantallas bajas ────────────────────────────────────────────────────────────────────
	-- Todo se achica, el XP y el distrito se resumen en la barra y la pista sube al slot top:
	-- abajo están el joystick, el botón de salto y las acciones.
	Kit.bindCompact(function(isCompact: boolean)
		for _, entry in sized do
			entry.object.Size = if isCompact then entry.compact else entry.normal
		end
		compactMode = isCompact
		xpLabel.Visible = not isCompact
		renderDistrict()
		hintPanel.Parent = if isCompact then Kit.slot("top") else Kit.slot("bottom")
	end)
end

return Hud
