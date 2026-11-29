local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")

local Remotes = require(ReplicatedStorage.Shared.Remotes)
local ShopCatalog = require(ReplicatedStorage.Shared.ShopCatalog)
local DataService = require(script.Parent.DataService)

local tools = ServerStorage:WaitForChild("Tools")

local ShopService = {}

local function giveTool(player: Player, toolName: string)
	local template = tools:FindFirstChild(toolName)
	if not template then
		warn("No tool named", toolName)
		return
	end
	template:Clone().Parent = player:WaitForChild("Backpack")
	template:Clone().Parent = player:WaitForChild("StarterGear")
end

local function onBuy(player: Player, itemId: unknown)
	local item = typeof(itemId) == "string" and ShopCatalog[itemId]
	local data = DataService.Get(player)
	if not item or not data then
		return
	end
	if data.owned[itemId] then
		Remotes.PurchaseResult:FireClient(player, itemId, false, "owned")
		return
	end
	if data.coins < item.price then
		Remotes.PurchaseResult:FireClient(player, itemId, false, "coins")
		return
	end
	DataService.AddCoins(player, -item.price)
	data.owned[itemId] = true
	giveTool(player, item.tool)
	Remotes.PurchaseResult:FireClient(player, itemId, true)
end

function ShopService.Start()
	Remotes.BuyItem.OnServerEvent:Connect(onBuy)
	DataService.Loaded:Connect(function(player, data)
		for itemId in data.owned do
			local item = ShopCatalog[itemId]
			if item then
				giveTool(player, item.tool)
			end
		end
	end)
end

return ShopService
