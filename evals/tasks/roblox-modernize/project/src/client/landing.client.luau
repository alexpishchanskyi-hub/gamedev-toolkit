local Players = game:GetService("Players")

local player = Players.LocalPlayer
local character = player.Character or player.CharacterAdded:Wait()
local humanoid = character:WaitForChild("Humanoid")

local anim = Instance.new("Animation")
anim.AnimationId = "rbxassetid://507771019"
local track = humanoid:LoadAnimation(anim)
track:Play()

local head = character:WaitForChild("Head")
local ray = Ray.new(head.Position, Vector3.new(0, -50, 0))
local hit = workspace:FindPartOnRay(ray, character)
if hit then
	print("standing on", hit.Name)
end
