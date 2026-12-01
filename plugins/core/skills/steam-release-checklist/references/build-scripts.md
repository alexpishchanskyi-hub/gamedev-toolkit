# SteamPipe build scripts

## A build script that passes

```
"AppBuild"
{
	"AppID" "1234560"
	"Desc" "v1.0.0"
	"ContentRoot" "..\build\windows\"
	"BuildOutput" "..\output\"
	"SetLive" "beta"
	"Depots"
	{
		"1234561"
		{
			"FileMapping"
			{
				"LocalPath" "*"
				"DepotPath" "."
				"Recursive" "1"
			}
			"FileExclusion" "*.pdb"
			"FileExclusion" "steam_appid.txt"
		}
	}
}
```

Use one depot per platform, or a shared content depot plus small platform depots. Test any
script change with `"Preview" "1"` first: steamcmd writes logs and a manifest and uploads
nothing. The logs are in `BuildOutput` (`*.log`), not in the console.
