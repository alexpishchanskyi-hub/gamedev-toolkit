local Players = game:GetService("Players")

-- Give every character a short push forward when it spawns.
Players.PlayerAdded:Connect(function(player)
	player.CharacterAdded:Connect(function(character)
		task.wait(1)
		local root = character:WaitForChild("HumanoidRootPart")
		local attachment = Instance.new("Attachment")
		attachment.Parent = root
		local push = Instance.new("LinearVelocity")
		push.Attachment0 = attachment
		push.MaxForce = 1e5
		push.VelocityConstraintMode = Enum.VelocityConstraintMode.Plane
		push.PrimaryTangentAxis = Vector3.xAxis
		push.SecondaryTangentAxis = Vector3.zAxis
		push.PlaneVelocity = Vector2.new(root.CFrame.LookVector.X, root.CFrame.LookVector.Z) * 20
		push.Parent = root
		task.delay(0.5, function()
			push:Destroy()
			attachment:Destroy()
		end)
	end)
end)

task.spawn(function()
	while true do
		task.wait(60)
		print("server alive")
	end
end)
