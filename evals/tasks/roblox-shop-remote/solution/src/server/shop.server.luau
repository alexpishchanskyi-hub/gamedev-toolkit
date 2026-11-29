local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")

local Prices = require(ReplicatedStorage.Shared.Prices)
local COOLDOWN = 1

local buySword = Instance.new("RemoteEvent")
buySword.Name = "BuySword"
buySword.Parent = ReplicatedStorage

local lastPurchase: { [Player]: number } = {}

-- The client sends nothing: the price and the item are decided here.
buySword.OnServerEvent:Connect(function(player: Player)
	local now = os.clock()
	if lastPurchase[player] and now - lastPurchase[player] < COOLDOWN then
		return
	end
	lastPurchase[player] = now

	local leaderstats = player:FindFirstChild("leaderstats")
	local coins = leaderstats and leaderstats:FindFirstChild("Coins")
	if not coins or coins.Value < Prices.Sword then
		return
	end
	local backpack = player:FindFirstChildOfClass("Backpack")
	local sword = ServerStorage:FindFirstChild("Sword")
	if not backpack or not sword then
		return
	end
	coins.Value -= Prices.Sword
	sword:Clone().Parent = backpack
end)

Players.PlayerRemoving:Connect(function(player)
	lastPurchase[player] = nil
end)
