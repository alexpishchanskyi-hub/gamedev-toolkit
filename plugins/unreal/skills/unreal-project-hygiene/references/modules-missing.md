# Rebuilding stale editor modules

## "Modules are missing or built with a different engine version"

This dialog on open means the C++ binaries are stale. In order:
1. Close the editor.
2. Build from the command line (Windows):
   `"<UE>/Engine/Build/BatchFiles/Build.bat" <Project>Editor Win64 Development -Project="<abs path>/<Project>.uproject" -WaitMutex`
3. If it still fails, delete `Binaries/` and `Intermediate/` (generated, safe to delete),
   regenerate project files (right-click the `.uproject` → Generate Visual Studio project files),
   and build again.
4. Read the first `error C` / `error LNK` / UHT error in the output. That's the real cause.

Ask before deleting folders, even generated ones, if the user has uncommitted work there
(for example a `Saved/` folder holding their only autosaves).
