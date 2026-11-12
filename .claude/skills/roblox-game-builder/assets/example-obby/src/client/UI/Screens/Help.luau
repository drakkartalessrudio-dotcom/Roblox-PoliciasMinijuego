--[[
	Help: botón "Controls" en el riel izquierdo (debajo del chat) y ventana con los
	controles de la entrada que está usando el jugador. Los textos están en inglés y
	Kit.t los traduce con Strings.csv.
]]

local Help = {}

function Help.mount(Kit: any)
	local modal = Kit.modal(Kit.t("Controls"))
	local text = Kit.label({ kind = "body", parent = modal.content, size = UDim2.fromOffset(420, 96) })
	local function render()
		local preferred = Kit.Input.preferred()
		if preferred == Enum.PreferredInput.Touch then
			text.Text = Kit.t("Move with the joystick and jump with the button on the right. Avoid the orange lava.")
		elseif preferred == Enum.PreferredInput.Gamepad then
			text.Text = Kit.t("Left stick: move · A: jump. Avoid the orange lava.")
		else
			text.Text = Kit.t("WASD: move · Space: jump. Avoid the orange lava.")
		end
	end
	Kit.Input.onChanged(render)
	Kit.bindLocale(render)

	Kit.button({
		text = Kit.t("Controls"),
		variant = "secondary",
		binding = { keyboard = Enum.KeyCode.H, gamepad = Enum.KeyCode.ButtonX },
		parent = Kit.slot("left"),
		onActivated = function()
			if modal:isOpen() then
				modal:close()
			else
				modal:open()
			end
		end,
	})
end

return Help
