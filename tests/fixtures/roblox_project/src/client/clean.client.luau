local Players = game:GetService("Players")
local UserInputService = game:GetService("UserInputService")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local remote = ReplicatedStorage:WaitForChild("Remote")
local player = Players.LocalPlayer
local character = player.Character or player.CharacterAdded:Wait()
local humanoid = character:WaitForChild("Humanoid")
local animator = humanoid:WaitForChild("Animator")

local function delay(seconds: number)
	task.wait(seconds)
end

UserInputService.InputBegan:Connect(function(input, processed)
	if not processed and input.KeyCode == Enum.KeyCode.Space then
		remote:FireServer("jump")
	end
end)

RunService.RenderStepped:Connect(function(dt)
	local params = RaycastParams.new()
	local result = workspace:Raycast(character:GetPivot().Position, Vector3.new(0, -10, 0), params)
end)

local part = Instance.new("Part")
part.Anchored = true
part.Parent = workspace

local track = animator:LoadAnimation(Instance.new("Animation"))
local message = `Loaded {player.Name}; wait() and spawn() inside a string are fine`
local long = [[
	while true do
	end
]]
delay(1)
task.spawn(function()
	while true do
		task.wait(0.5)
	end
end)
print(tick(), message, long)
