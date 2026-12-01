# Uploading and releasing on Steam

## Uploading (the user runs this)

```
steamcmd +login <build_account> +run_app_build <path>\app_build_<appid>.vdf +quit
```

- Use a dedicated build account with "Edit App Metadata" and "Publish App Changes To Steam".
- "Login Denied" usually means Steam Guard: `set_steam_guard_code <code>`, then log in again.
  On CI, log in once by hand and keep `<steamcmd>/config/config.vdf` between runs.
- Setting a build live for a released app needs Steam Guard (mobile app or phone). After
  changing account security, Steam makes you wait 3 days.

## Release timeline (Steamworks docs)

1. **Store page set to "Coming Soon" for at least 2 weeks** before release.
2. **Store page review**: usually 3-5 business days. Submit it at least 7 (business) days
   before you need it live. The store page is submitted before the build.
3. **Build review**: upload a mostly final build to the default branch. Both checklists
   (store page, build) must be approved before you can release.
4. **Release is manual**: approved games don't release themselves. Press "Release App"
   (needs "Publish app changes to Steam" and "Manage pricing and discounts"). You can't
   release while a trailer is still converting.

Work backwards from the launch date with the user and point out anything that's too late.

## Smaller patches

SteamPipe diffs files in roughly 1 MB chunks. Keep pack files to 1-2 GB, grouped by level
or feature. Don't reorder assets between builds, and don't compress whole pack files
(compress per asset if at all). Unreal: package with
`-patchpaddingalign=1048576 -blocksize=1048576`.
