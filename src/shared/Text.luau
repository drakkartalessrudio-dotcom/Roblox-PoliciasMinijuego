--[[
	Text · marcador de texto para los datos (roblox-ui-designer).

	Un dato del juego que lleva texto para el jugador (el nombre de una herramienta en Catalog, una
	pista en Config) lo escribe en inglés dentro de Text.mark("..."). No cambia el texto: solo lo
	señala, para que scripts/sync_strings.py lo encuentre y lo agregue a Strings.csv. Al mostrarlo,
	la UI lo pide con Kit.t(dato.name).

	  Catalog.tools = {
	      { id = "pie", name = Text.mark("Pie"), description = Text.mark("Stuns a cop for 2 s") },
	  }
	  label.Text = Kit.t(tool.name)

	Un dato que debe seguir siendo un literal (un valor de Config que LiveOps ajusta) no puede llamar a
	Text.mark: se marca con el comentario arroba-text pegado después del literal (ver references/localization.md).

	En el servidor sirve para el texto del mundo (carteles, ProximityPrompt, nombres sobre los
	personajes): se escribe en inglés y cada cliente lo traduce con Kit/WorldText.luau.

	  prompt.ActionText = Text.mark("Rescue")
	  title.Text = Text.mark("Level {level}", { level = 7 })   --> "Level 7" (se traduce a "Nivel 7")

	No usa nada del cliente: sirve en datos compartidos y en el servidor.
]]

local Text = {}

-- Con `args` reemplaza los marcadores {nombre}: así el servidor arma el texto en inglés listo para
-- mostrar y el cliente lo reconoce y lo traduce (Kit/WorldText.luau).
function Text.mark(text: string, args: { [string]: any }?): string
	if not args then
		return text
	end
	return (string.gsub(text, "{([%w_]+)}", function(name: string)
		local value = args[name]
		if value == nil then
			return nil
		end
		return tostring(value)
	end))
end

return Text
