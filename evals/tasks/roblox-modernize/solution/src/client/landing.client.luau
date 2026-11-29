local Players = game:GetService("Players")

local player = Players.LocalPlayer
local character = player.Character or player.CharacterAdded:Wait()
local humanoid = character:WaitForChild("Humanoid")
local animator = humanoid:WaitForChild("Animator")

local anim = Instance.new("Animation")
anim.AnimationId = "rbxassetid://507771019"
local track = animator:LoadAnimation(anim)
track:Play()

local head = character:WaitForChild("Head")
local params = RaycastParams.new()
params.FilterType = Enum.RaycastFilterType.Exclude
params.FilterDescendantsInstances = { character }
local result = workspace:Raycast(head.Position, Vector3.new(0, -50, 0), params)
if result then
	print("standing on", result.Instance.Name)
end
