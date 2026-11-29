local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Remotes = require(ReplicatedStorage.Shared.Remotes)
local ShopCatalog = require(ReplicatedStorage.Shared.ShopCatalog)

local localPlayer = Players.LocalPlayer

local MESSAGES = {
	owned = "You already own this.",
	coins = "Not enough coins.",
}

local ShopController = {}

function ShopController.Start()
	local gui = localPlayer:WaitForChild("PlayerGui"):WaitForChild("Shop")
	local list = gui:WaitForChild("Items")
	local template = list:WaitForChild("Template")
	local status = gui:WaitForChild("Status")
	template.Visible = false

	for itemId, item in ShopCatalog do
		local button = template:Clone()
		button.Name = itemId
		button.Title.Text = itemId
		button.Price.Text = tostring(item.price)
		button.Description.Text = item.description
		button.Visible = true
		button.Activated:Connect(function()
			Remotes.BuyItem:FireServer(itemId)
		end)
		button.Parent = list
	end

	Remotes.PurchaseResult.OnClientEvent:Connect(function(itemId, ok, reason)
		status.Text = if ok then "Bought " .. itemId .. "!" else MESSAGES[reason] or "Purchase failed."
		task.delay(3, function()
			status.Text = ""
		end)
	end)
end

return ShopController
