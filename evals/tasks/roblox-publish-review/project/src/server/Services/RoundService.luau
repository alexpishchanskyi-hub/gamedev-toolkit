local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local Remotes = require(ReplicatedStorage.Shared.Remotes)
local Signal = require(ReplicatedStorage.Shared.Signal)

local RoundService = {
	RoundStarted = Signal.new(),
	RoundEnded = Signal.new(),
	state = "Intermission",
}

local lobby = workspace:WaitForChild("Lobby")
local arena = workspace:WaitForChild("Arena")
local currentEndsAt = 0

local function broadcast(state: string, endsAt: number)
	RoundService.state = state
	currentEndsAt = endsAt
	Remotes.RoundState:FireAllClients(state, endsAt)
end

local function teleportAll(spawnFolder: Instance)
	local points = spawnFolder:GetChildren()
	for i, player in Players:GetPlayers() do
		local character = player.Character
		if character and character:FindFirstChild("HumanoidRootPart") then
			local point = points[(i - 1) % #points + 1]
			character:PivotTo(point.CFrame + Vector3.new(0, 3, 0))
		end
	end
end

local function runRound()
	broadcast("Intermission", os.time() + Config.INTERMISSION)
	task.wait(Config.INTERMISSION)
	if #Players:GetPlayers() < Config.MIN_PLAYERS then
		return
	end
	teleportAll(arena.Spawns)
	RoundService.RoundStarted:Fire()
	broadcast("Round", os.time() + Config.ROUND_LENGTH)
	task.wait(Config.ROUND_LENGTH)
	RoundService.state = "Ending"
	RoundService.RoundEnded:Fire()
	teleportAll(lobby.Spawns)
end

function RoundService.Start()
	-- Late joiners get the current state instead of waiting for the next change.
	Players.PlayerAdded:Connect(function(player)
		Remotes.RoundState:FireClient(player, RoundService.state, currentEndsAt)
	end)
	task.spawn(function()
		while true do
			runRound()
			task.wait(1)
		end
	end)
end

return RoundService
