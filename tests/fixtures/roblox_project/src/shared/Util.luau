local Util = {}

function Util.env()
	return getfenv(2)
end

function Util.run(source: string)
	return loadstring(source)()
end

return Util
