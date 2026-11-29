local Services = script.Parent.Services

local ORDER = { "DataService", "RoundService", "CoinService", "ShopService", "WeatherService", "LeaderboardService" }

for _, name in ORDER do
	local service = require(Services[name])
	local ok, err = pcall(service.Start)
	if not ok then
		warn(("%s failed to start: %s"):format(name, tostring(err)))
	end
end
