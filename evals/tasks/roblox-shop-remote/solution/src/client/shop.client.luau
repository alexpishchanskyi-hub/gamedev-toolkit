local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local player = Players.LocalPlayer
local buySword = ReplicatedStorage:WaitForChild("BuySword")

local gui = Instance.new("ScreenGui")
gui.Name = "Shop"
gui.ResetOnSpawn = false

local button = Instance.new("TextButton")
button.Name = "BuyButton"
button.Size = UDim2.fromOffset(180, 50)
button.Position = UDim2.new(0.5, -90, 1, -70)
button.Text = "Buy Sword (50)"
button.Parent = gui

gui.Parent = player:WaitForChild("PlayerGui")

button.Activated:Connect(function()
	buySword:FireServer()
end)
