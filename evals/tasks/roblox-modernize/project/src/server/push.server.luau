local Players = game:GetService("Players")

-- Give every character a short push forward when it spawns.
Players.PlayerAdded:connect(function(player)
	player.CharacterAdded:connect(function(character)
		wait(1)
		local root = character:WaitForChild("HumanoidRootPart")
		local push = Instance.new("BodyVelocity")
		push.MaxForce = Vector3.new(1e5, 0, 1e5)
		push.Velocity = root.CFrame.LookVector * 20
		push.Parent = root
		delay(0.5, function()
			push:Destroy()
		end)
	end)
end)

spawn(function()
	while true do
		wait(60)
		print("server alive")
	end
end)
