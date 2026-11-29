local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Remotes = require(ReplicatedStorage.Shared.Remotes)

local CoinEffects = {}

local function popup(position: Vector3, amount: number)
	local anchor = Instance.new("Part")
	anchor.Anchored = true
	anchor.CanCollide = false
	anchor.Transparency = 1
	anchor.Size = Vector3.one * 0.2
	anchor.Position = position

	local billboard = Instance.new("BillboardGui")
	billboard.Size = UDim2.fromOffset(80, 30)
	billboard.AlwaysOnTop = true
	local label = Instance.new("TextLabel")
	label.Size = UDim2.fromScale(1, 1)
	label.BackgroundTransparency = 1
	label.TextColor3 = Color3.fromRGB(255, 215, 70)
	label.TextScaled = true
	label.Text = "+" .. amount
	label.Parent = billboard
	billboard.Parent = anchor
	anchor.Parent = workspace

	local rise = TweenService:Create(anchor, TweenInfo.new(0.8), { Position = position + Vector3.new(0, 4, 0) })
	TweenService:Create(label, TweenInfo.new(0.8), { TextTransparency = 1 }):Play()
	rise:Play()
	rise.Completed:Once(function()
		anchor:Destroy()
	end)
end

function CoinEffects.Start()
	Remotes.CoinCollected.OnClientEvent:Connect(popup)
end

return CoinEffects
