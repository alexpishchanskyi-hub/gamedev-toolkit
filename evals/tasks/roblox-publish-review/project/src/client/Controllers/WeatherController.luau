local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Remotes = require(ReplicatedStorage.Shared.Remotes)

local RAIN_RATE = { Clear = 0, Overcast = 0, Rain = 120, Storm = 400 }

local WeatherController = {}

function WeatherController.Start()
	local camera = workspace.CurrentCamera
	local effects = ReplicatedStorage:WaitForChild("Effects")
	local rainPart = effects:WaitForChild("RainEmitter"):Clone()
	local emitter = rainPart:FindFirstChildWhichIsA("ParticleEmitter")
	emitter.Rate = 0
	rainPart.Parent = camera

	Remotes.WeatherChanged.OnClientEvent:Connect(function(name)
		emitter.Rate = RAIN_RATE[name] or 0
		local thunder = effects:FindFirstChild("Thunder")
		if name == "Storm" and thunder then
			thunder:Play()
		end
	end)

	RunService.RenderStepped:Connect(function()
		rainPart.CFrame = camera.CFrame * CFrame.new(0, 20, -10)
	end)
end

return WeatherController
