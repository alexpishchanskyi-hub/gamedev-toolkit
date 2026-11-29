local DataStoreService = game:GetService("DataStoreService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local Signal = require(ReplicatedStorage.Shared.Signal)

local store = DataStoreService:GetDataStore(Config.DATASTORE_NAME)
local sessions = {}
local pendingSaves = 0

local LOAD_ATTEMPTS = 3

local DataService = {
	Loaded = Signal.new(),
}

local function keyFor(player: Player): string
	return "player_" .. player.UserId
end

local function loadPlayer(player: Player)
	local ok, data
	for attempt = 1, LOAD_ATTEMPTS do
		ok, data = pcall(function()
			return store:GetAsync(keyFor(player))
		end)
		if ok then
			break
		end
		warn("Could not load data for", player.Name, data)
		if attempt < LOAD_ATTEMPTS then
			task.wait(2 ^ attempt)
		end
	end
	if not ok then
		-- Never start a session from defaults: saving it would overwrite the real data.
		player:Kick("Your data could not be loaded. Please rejoin in a moment.")
		return
	end
	data = data or { coins = Config.STARTING_COINS, owned = {} }
	if not player.Parent then
		return
	end
	sessions[player] = data

	local leaderstats = Instance.new("Folder")
	leaderstats.Name = "leaderstats"
	local coins = Instance.new("IntValue")
	coins.Name = "Coins"
	coins.Value = data.coins
	coins.Parent = leaderstats
	leaderstats.Parent = player
	DataService.Loaded:Fire(player, data)
end

local function savePlayer(player: Player)
	local data = sessions[player]
	if not data then
		return
	end
	pendingSaves += 1
	local ok, err = pcall(function()
		store:SetAsync(keyFor(player), data)
	end)
	pendingSaves -= 1
	if not ok then
		warn("Could not save data for", player.Name, err)
	end
end

function DataService.Get(player: Player)
	return sessions[player]
end

function DataService.AddCoins(player: Player, amount: number)
	local data = sessions[player]
	if not data then
		return
	end
	data.coins += amount
	player.leaderstats.Coins.Value = data.coins
end

function DataService.Start()
	Players.PlayerAdded:Connect(loadPlayer)
	for _, player in Players:GetPlayers() do
		task.spawn(loadPlayer, player)
	end
	Players.PlayerRemoving:Connect(function(player)
		savePlayer(player)
		sessions[player] = nil
	end)
	game:BindToClose(function()
		for _, player in Players:GetPlayers() do
			task.spawn(savePlayer, player)
		end
		-- Also waits for saves started by PlayerRemoving. Roblox stops this after 30 seconds.
		while pendingSaves > 0 do
			task.wait()
		end
	end)
	task.spawn(function()
		while true do
			task.wait(Config.AUTOSAVE_INTERVAL)
			for _, player in Players:GetPlayers() do
				savePlayer(player)
			end
		end
	end)
end

return DataService
