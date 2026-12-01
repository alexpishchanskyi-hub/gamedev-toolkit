# Code that lives only in Studio

## Code that lives only in Studio

If there's no project on disk but a Roblox Studio MCP server is connected, read the scripts
through it (read-only). Write them to a temporary folder that mirrors the game tree
(`ServerScriptService/...`, with `.server.luau` / `.client.luau` / `.luau` names). Add a
`default.project.json` that maps the services, then run the linter on that folder. Don't edit
scripts in the user's place without asking.
