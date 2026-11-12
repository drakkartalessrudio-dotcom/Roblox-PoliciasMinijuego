--[[
	Style · plantilla del contrato de la fábrica (roblox-game-builder).

	Lee el tema del juego (src/shared/Theme.json, dueño: roblox-art-director) y lo
	entrega listo para usar. La UI, el mundo y los efectos piden colores, fuentes,
	materiales y métricas por rol, en lugar de escribir valores en el código:

	  Style.color("hazard")       -- Color3 del rol (o de un color de la paleta)
	  Style.font("heading")       -- Font para TextLabel.FontFace
	  Style.material("surface")   -- Enum.Material del rol
	  Style.metric("cornerRadius")-- número de Theme.ui
	  Style.applyLighting("default") -- servidor: aplica un preset de iluminación a todos
	  Style.applyLighting("neon", 1.2) -- cliente: lo cambia solo para ese jugador, con transición

	Un rol que no existe en el tema es un error de programación y falla en el acto.
	LightingStyle y PrioritizeLightingQuality no se cambian por script: van en
	default.project.json (ver references/hooks.md).
]]

local RunService = game:GetService("RunService")

local Theme: any = require(script.Parent:WaitForChild("Theme"))

local Style = {}

local colorCache: { [string]: Color3 } = {}
local fontCache: { [string]: Font } = {}

local function hexOf(reference: string): string?
	if string.match(reference, "^#%x%x%x%x%x%x$") then
		return reference
	end
	local palette = Theme.palette or {}
	local roles = Theme.roles or {}
	local swatch = roles[reference] or reference
	local hex = palette[swatch]
	return if type(hex) == "string" then hex else nil
end

-- Color3 de un rol ("hazard"), de un color de la paleta ("lava") o de un "#RRGGBB".
function Style.color(reference: string): Color3
	local cached = colorCache[reference]
	if cached then
		return cached
	end
	local hex = hexOf(reference)
	if not hex then
		error(`[Style] El color "{reference}" no está en Theme.json`, 2)
	end
	local color = Color3.fromHex(hex)
	colorCache[reference] = color
	return color
end

-- Font de un tipo de texto del tema ("heading", "body", "label", "number").
function Style.font(kind: string): Font
	local cached = fontCache[kind]
	if cached then
		return cached
	end
	local spec = Theme.fonts and Theme.fonts[kind]
	if type(spec) ~= "table" then
		error(`[Style] La fuente "{kind}" no está en Theme.json`, 2)
	end
	local ok, font = pcall(function()
		local family = Font.fromEnum((Enum.Font :: any)[spec.font]).Family
		local weight = (Enum.FontWeight :: any)[spec.weight or "Regular"]
		return Font.new(family, weight, Enum.FontStyle.Normal)
	end)
	if not ok then
		warn(`[Style] Fuente "{kind}" inválida en Theme.json ({font}); se usa BuilderSans`)
		font = Font.fromEnum(Enum.Font.BuilderSans)
	end
	fontCache[kind] = font
	return font
end

-- Material de un rol ("surface", "hazard"...). Sin entrada en el tema, SmoothPlastic.
function Style.material(role: string): Enum.Material
	local name = Theme.materials and Theme.materials[role]
	if type(name) ~= "string" then
		return Enum.Material.SmoothPlastic
	end
	local ok, material = pcall(function()
		return (Enum.Material :: any)[name]
	end)
	return if ok and material then material else Enum.Material.SmoothPlastic
end

-- Métrica de UI del tema ("cornerRadius", "spacing", "minTouchTarget"...).
function Style.metric(name: string): number
	local value = Theme.ui and Theme.ui[name]
	if type(value) ~= "number" then
		error(`[Style] La métrica "{name}" no está en Theme.json`, 2)
	end
	return value
end

local function ensureChild(parent: Instance, className: string): Instance
	local existing = parent:FindFirstChildOfClass(className)
	if existing then
		return existing
	end
	local child = Instance.new(className)
	child.Parent = parent
	return child
end

-- Aplica un preset de Theme.lighting.presets. Las propiedades que el preset no define quedan
-- como estaban. Dos usos:
--   · servidor, sin `fadeSeconds`: fija el ambiente de todos (Lighting replica a los clientes);
--   · cliente, con `fadeSeconds`: cambia solo para ese jugador, con transición (el ambiente
--     de cada distrito, ver client/Scenery). Los cambios locales no se replican.
-- Además de la luz, un preset puede traer `sky` (estrellas, tamaño de sol y luna, o un skybox
-- propio con `skybox = { bk, dn, ft, lf, rt, up }`) y `clouds` (cobertura, densidad y color).
function Style.applyLighting(presetName: string?, fadeSeconds: number?)
	local isServer = RunService:IsServer()
	assert(isServer or fadeSeconds ~= nil, "[Style] en el cliente, applyLighting necesita fadeSeconds (los cambios son locales)")
	local Lighting = game:GetService("Lighting")
	local presets = Theme.lighting and Theme.lighting.presets or {}
	local preset = presets[presetName or "default"]
	if type(preset) ~= "table" then
		warn(`[Style] No hay preset de iluminación "{presetName or "default"}" en Theme.json`)
		return
	end

	-- Primero se junta todo lo que cambia (instancia → propiedad → valor) y al final se
	-- fija de golpe o se anima, según haya `fadeSeconds`.
	local plan: { [Instance]: { [string]: any } } = {}
	local instant: { [Instance]: { [string]: any } } = {} -- lo que no se puede animar
	local function put(target: { [Instance]: { [string]: any } }, instance: Instance, property: string, value: any)
		local properties = target[instance]
		if not properties then
			properties = {}
			target[instance] = properties
		end
		properties[property] = value
	end

	local numbers = {
		clockTime = "ClockTime",
		brightness = "Brightness",
		exposure = "ExposureCompensation",
		environmentDiffuseScale = "EnvironmentDiffuseScale",
		environmentSpecularScale = "EnvironmentSpecularScale",
		shadowSoftness = "ShadowSoftness",
	}
	for key, property in numbers do
		if type(preset[key]) == "number" then
			put(plan, Lighting, property, preset[key])
		end
	end
	local colors = {
		ambient = "Ambient",
		outdoorAmbient = "OutdoorAmbient",
		colorShiftTop = "ColorShift_Top",
		colorShiftBottom = "ColorShift_Bottom",
	}
	for key, property in colors do
		if type(preset[key]) == "string" then
			put(plan, Lighting, property, Style.color(preset[key]))
		end
	end
	if type(preset.globalShadows) == "boolean" then
		put(instant, Lighting, "GlobalShadows", preset.globalShadows)
	end
	if type(preset.fog) == "table" then
		if preset.fog.color then
			put(plan, Lighting, "FogColor", Style.color(preset.fog.color))
		end
		put(plan, Lighting, "FogStart", preset.fog.start or Lighting.FogStart)
		put(plan, Lighting, "FogEnd", preset.fog["end"] or Lighting.FogEnd)
	end
	if type(preset.atmosphere) == "table" then
		local atmosphere = ensureChild(Lighting, "Atmosphere") :: Atmosphere
		local values = preset.atmosphere
		put(plan, atmosphere, "Density", values.density or atmosphere.Density)
		put(plan, atmosphere, "Offset", values.offset or atmosphere.Offset)
		put(plan, atmosphere, "Glare", values.glare or atmosphere.Glare)
		put(plan, atmosphere, "Haze", values.haze or atmosphere.Haze)
		if values.color then
			put(plan, atmosphere, "Color", Style.color(values.color))
		end
		if values.decay then
			put(plan, atmosphere, "Decay", Style.color(values.decay))
		end
	end
	if type(preset.colorCorrection) == "table" then
		local effect = ensureChild(Lighting, "ColorCorrectionEffect") :: ColorCorrectionEffect
		local values = preset.colorCorrection
		put(plan, effect, "Brightness", values.brightness or effect.Brightness)
		put(plan, effect, "Contrast", values.contrast or effect.Contrast)
		put(plan, effect, "Saturation", values.saturation or effect.Saturation)
		if values.tint then
			put(plan, effect, "TintColor", Style.color(values.tint))
		end
	end
	if type(preset.bloom) == "table" then
		local effect = ensureChild(Lighting, "BloomEffect") :: BloomEffect
		put(plan, effect, "Intensity", preset.bloom.intensity or effect.Intensity)
		put(plan, effect, "Size", preset.bloom.size or effect.Size)
		put(plan, effect, "Threshold", preset.bloom.threshold or effect.Threshold)
	end
	if type(preset.sunRays) == "table" then
		local effect = ensureChild(Lighting, "SunRaysEffect") :: SunRaysEffect
		put(plan, effect, "Intensity", preset.sunRays.intensity or effect.Intensity)
		put(plan, effect, "Spread", preset.sunRays.spread or effect.Spread)
	elseif not isServer then
		-- Al cambiar de ambiente, los rayos de sol del anterior no se quedan en uno nublado o de noche.
		local effect = Lighting:FindFirstChildOfClass("SunRaysEffect")
		if effect then
			put(plan, effect, "Intensity", 0)
		end
	end
	if type(preset.sky) == "table" then
		local sky = ensureChild(Lighting, "Sky") :: Sky
		local values = preset.sky
		put(instant, sky, "StarCount", values.starCount or 3000)
		put(instant, sky, "SunAngularSize", values.sunSize or 21)
		put(instant, sky, "MoonAngularSize", values.moonSize or 11)
		put(instant, sky, "CelestialBodiesShown", values.celestialBodies ~= false)
		if type(values.skybox) == "table" then
			-- IDs que sube el usuario (nunca se inventan): cada cara es "rbxassetid://…".
			local faces = { bk = "SkyboxBk", dn = "SkyboxDn", ft = "SkyboxFt", lf = "SkyboxLf", rt = "SkyboxRt", up = "SkyboxUp" }
			for key, property in faces do
				if type(values.skybox[key]) == "string" then
					put(instant, sky, property, values.skybox[key])
				end
			end
		end
	end
	local terrain = game:GetService("Workspace"):FindFirstChildOfClass("Terrain")
	local clouds = if terrain then terrain:FindFirstChildOfClass("Clouds") else nil
	if clouds and type(preset.clouds) == "table" then
		put(plan, clouds, "Cover", math.clamp(tonumber(preset.clouds.cover) or clouds.Cover, 0, 1))
		put(plan, clouds, "Density", math.clamp(tonumber(preset.clouds.density) or clouds.Density, 0, 1))
		if preset.clouds.color then
			put(plan, clouds, "Color", Style.color(preset.clouds.color))
		end
	end

	for instance, properties in instant do
		for property, value in properties do
			(instance :: any)[property] = value
		end
	end
	local TweenService = game:GetService("TweenService")
	for instance, properties in plan do
		if fadeSeconds and fadeSeconds > 0 then
			TweenService:Create(instance, TweenInfo.new(fadeSeconds, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut), properties):Play()
		else
			for property, value in properties do
				(instance :: any)[property] = value
			end
		end
	end
end

return Style
