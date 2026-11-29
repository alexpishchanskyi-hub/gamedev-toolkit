local controllers = script.Parent:WaitForChild("Controllers")

for _, module in controllers:GetChildren() do
	if module:IsA("ModuleScript") then
		local controller = require(module)
		task.spawn(controller.Start)
	end
end
