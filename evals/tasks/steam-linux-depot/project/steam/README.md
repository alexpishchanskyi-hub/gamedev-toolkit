# Steam uploads

App 3105520 (Tidebound). Depots, as set up in Steamworks > SteamPipe > Depots:

| Depot | Contents | Operating system |
| --- | --- | --- |
| 3105521 | Windows 64-bit build | Windows |
| 3105522 | Linux 64-bit build | Linux + SteamOS |

CI writes each platform's build to `build/<platform>/` and archives the folder as it is. `upload.sh`
runs the app build script; steamcmd writes logs and manifests to `steam/output/`.
