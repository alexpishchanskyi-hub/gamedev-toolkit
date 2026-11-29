local Players = game:GetService("Players")
local DataStoreService = game:GetService("DataStoreService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local remote = ReplicatedStorage:WaitForChild("Remote")
local player = Players.LocalPlayer

-- wait(5) in a comment is fine, and so is the text "wait(5)"
print("call wait(5) later")
remote:FireServer(player, "jump")
remote.OnServerEvent:connect(function() end)
local loaded = game.ServerStorage:FindFirstChild("Secrets")
local humanoid = player.Character:WaitForChild("Humanoid")
local track = humanoid:LoadAnimation(Instance.new("Animation"))
local hit = workspace:FindPartOnRay(Ray.new(Vector3.zero, Vector3.yAxis))
spawn(function() end)
--[[ block comment:
delay(1, print)
]]
