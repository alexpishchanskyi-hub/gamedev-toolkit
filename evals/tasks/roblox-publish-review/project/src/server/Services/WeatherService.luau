local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Config = require(ReplicatedStorage.Shared.Config)
local Remotes = require(ReplicatedStorage.Shared.Remotes)

local WEATHER = {
	{ name = "Clear", fogEnd = 1000, brightness = 2, windSpeed = 0 },
	{ name = "Overcast", fogEnd = 600, brightness = 1.4, windSpeed = 4 },
	{ name = "Rain", fogEnd = 350, brightness = 1, windSpeed = 10 },
	{ name = "Storm", fogEnd = 180, brightness = 0.6, windSpeed = 22 },
}

local WeatherService = {
	current = WEATHER[1],
}

local function applyWeather(weather)
	WeatherService.current = weather
	local tween = TweenService:Create(Lighting, TweenInfo.new(8), {
		FogEnd = weather.fogEnd,
		Brightness = weather.brightness,
	})
	tween:Play()
	workspace.GlobalWind = Vector3.new(weather.windSpeed, 0, weather.windSpeed * 0.3)
end

local function notifyClients(name: string)
	Remotes.WeatherChanged:FireAllClients(name)
end

function WeatherService.Start()
	applyWeather(WEATHER[1])
	local index = 1
	local lastChange = os.clock()
	task.spawn(function()
		while true do
			if os.clock() - lastChange >= Config.WEATHER_INTERVAL then
				lastChange = os.clock()
				index = index % #WEATHER + 1
				applyWeather(WEATHER[index])
				task.defer(notifyClients, WEATHER[index].name)
			end
		end
	end)
end

return WeatherService
