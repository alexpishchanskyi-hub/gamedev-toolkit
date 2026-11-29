local DataStoreService = game:GetService("DataStoreService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local Remotes = require(ReplicatedStorage.Shared.Remotes)

local board = DataStoreService:GetOrderedDataStore("MostCoins")

local LeaderboardService = {}

local function publishScores()
	for _, player in Players:GetPlayers() do
		local stats = player:FindFirstChild("leaderstats")
		if stats then
			local ok, err = pcall(function()
				board:SetAsync(tostring(player.UserId), stats.Coins.Value)
			end)
			if not ok then
				warn("Could not publish score for", player.Name, err)
			end
		end
	end
end

local function fetchTop()
	local ok, pages = pcall(function()
		return board:GetSortedAsync(false, Config.LEADERBOARD_SIZE)
	end)
	if not ok then
		return nil
	end
	local top = {}
	for rank, entry in pages:GetCurrentPage() do
		local nameOk, name = pcall(Players.GetNameFromUserIdAsync, Players, tonumber(entry.key))
		table.insert(top, { rank = rank, name = nameOk and name or "?", coins = entry.value })
	end
	return top
end

function LeaderboardService.Start()
	task.spawn(function()
		while true do
			publishScores()
			local top = fetchTop()
			if top then
				Remotes.LeaderboardUpdated:FireAllClients(top)
			end
			task.wait(Config.LEADERBOARD_REFRESH)
		end
	end)
end

return LeaderboardService
