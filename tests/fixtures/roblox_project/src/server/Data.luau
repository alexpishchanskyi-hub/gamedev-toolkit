local DataStoreService = game:GetService("DataStoreService")
local store = DataStoreService:GetDataStore("PlayerData")

local Data = {}

function Data.load(userId: number)
	local ok, result = pcall(store.GetAsync, store, userId)
	if not ok then
		warn("load failed", result)
		return nil
	end
	return result
end

function Data.save(userId: number, value)
	local ok, err = pcall(function()
		store:UpdateAsync(userId, function(old)
			return value
		end)
	end)
	return ok, err
end

return Data
