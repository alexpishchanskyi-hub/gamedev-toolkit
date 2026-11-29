local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Format = require(ReplicatedStorage.Shared.Format)
local Remotes = require(ReplicatedStorage.Shared.Remotes)

local localPlayer = Players.LocalPlayer

local HudController = {}

local function rebuildBoard(board: Instance, top)
	for _, row in board:GetChildren() do
		if row:IsA("TextLabel") then
			row:Destroy()
		end
	end
	for _, entry in top do
		local row = Instance.new("TextLabel")
		row.Name = "Rank" .. entry.rank
		row.LayoutOrder = entry.rank
		row.Size = UDim2.new(1, 0, 0, 24)
		row.BackgroundTransparency = 1
		row.Text = ("%d. %s  %s"):format(entry.rank, entry.name, Format.commas(entry.coins))
		row.Parent = board
	end
end

function HudController.Start()
	local gui = localPlayer:WaitForChild("PlayerGui"):WaitForChild("Hud")
	local stateLabel = gui:WaitForChild("State")
	local coinsLabel = gui:WaitForChild("Coins")
	local board = gui:WaitForChild("Leaderboard")

	local state, endsAt = "Intermission", 0
	Remotes.RoundState.OnClientEvent:Connect(function(newState, newEndsAt)
		state, endsAt = newState, newEndsAt
	end)
	RunService.Heartbeat:Connect(function()
		local left = endsAt - workspace:GetServerTimeNow()
		stateLabel.Text = (state == "Round" and "Round ends in " or "Next round in ") .. Format.time(left)
	end)

	local coins = localPlayer:WaitForChild("leaderstats"):WaitForChild("Coins")
	coins.Changed:Connect(function(value)
		coinsLabel.Text = Format.commas(value)
	end)
	coinsLabel.Text = Format.commas(coins.Value)

	Remotes.LeaderboardUpdated.OnClientEvent:Connect(function(top)
		rebuildBoard(board, top)
	end)
end

return HudController
