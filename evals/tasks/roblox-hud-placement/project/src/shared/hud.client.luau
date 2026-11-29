local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)

local player = Players.LocalPlayer
local gui = Instance.new("ScreenGui")
gui.Name = "Hud"
gui.ResetOnSpawn = false

local label = Instance.new("TextLabel")
label.Name = "HudLabel"
label.Size = UDim2.fromOffset(220, 40)
label.Text = Config.hudTitle
label.Parent = gui

gui.Parent = player:WaitForChild("PlayerGui")
