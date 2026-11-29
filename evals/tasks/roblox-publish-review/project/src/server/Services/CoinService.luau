local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local Remotes = require(ReplicatedStorage.Shared.Remotes)
local DataService = require(script.Parent.DataService)
local RoundService = require(script.Parent.RoundService)

local coinTemplate = ServerStorage:WaitForChild("Coin")
local spawnArea = workspace:WaitForChild("Arena"):WaitForChild("CoinArea")
local coinsFolder = Instance.new("Folder")
coinsFolder.Name = "Coins"
coinsFolder.Parent = workspace

local CoinService = {}

local function randomPointInArea(): Vector3
	local size, cf = spawnArea.Size, spawnArea.CFrame
	local offset = Vector3.new((math.random() - 0.5) * size.X, 0, (math.random() - 0.5) * size.Z)
	return (cf * CFrame.new(offset)).Position + Vector3.new(0, 2, 0)
end

local function spawnCoin()
	local coin = coinTemplate:Clone()
	coin:PivotTo(CFrame.new(randomPointInArea()))
	CollectionService:AddTag(coin, "Coin")
	local taken = false
	coin.Touched:Connect(function(hit)
		local player = Players:GetPlayerFromCharacter(hit.Parent)
		if taken or not player or RoundService.state ~= "Round" then
			return
		end
		taken = true
		DataService.AddCoins(player, Config.COIN_VALUE)
		Remotes.CoinCollected:FireClient(player, coin.Position, Config.COIN_VALUE)
		coin:Destroy()
		task.delay(Config.COIN_RESPAWN, function()
			if RoundService.state == "Round" then
				spawnCoin()
			end
		end)
	end)
	coin.Parent = coinsFolder
end

function CoinService.Start()
	RoundService.RoundStarted:Connect(function()
		for _ = 1, Config.COINS_PER_ROUND do
			spawnCoin()
		end
	end)
	RoundService.RoundEnded:Connect(function()
		coinsFolder:ClearAllChildren()
	end)
end

return CoinService
