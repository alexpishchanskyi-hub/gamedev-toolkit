local ReplicatedStorage = game:GetService("ReplicatedStorage")

local AmbientController = {}

function AmbientController.Start()
	local sounds = ReplicatedStorage:WaitForChild("Effects"):WaitForChild("Ambient"):GetChildren()
	if #sounds == 0 then
		return
	end
	while true do
		task.wait(math.random(15, 40))
		local sound = sounds[math.random(#sounds)]
		if sound:IsA("Sound") then
			sound:Play()
		end
	end
end

return AmbientController
