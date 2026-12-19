# GitGetIt installers

For published builds, open [GitGetIt Releases](https://github.com/git-get-it/gitgetit-installer/releases)
and expand **Assets** to find the installer for your system. GitHub displays
a SHA-256 digest for each uploaded asset.

This directory contains the build scripts. Each successful local build writes
an installer and a matching SHA-256 file here. Git excludes those generated
files. The scripts under `online/` build older Python-dependent installers.
Keep them out of offline releases. GitHub sign-in, sync and cloud AI still need internet.

## Windows x64

Double-click **GitGetIt-Setup-windows-x64.exe**. The installer is unsigned, so
Windows may display an unknown publisher warning. Setup installs GitGetIt
under `%LOCALAPPDATA%\Programs\GitGetIt` for the current user. It includes
Electron, Python, Tk and the backend dependencies. No administrator rights
or separate ZIP are needed.

Close GitGetIt before reinstalling or uninstalling. Launch from the Start menu
or select the optional desktop shortcut during setup. Remove GitGetIt in
Settings under Apps or run `Uninstall.exe` in the installation folder.
The issue cache and credentials stay in your profile. Log out first to remove
your GitHub session from the system vault.

## Linux x86-64

After building, run `sh GitGetIt-linux-x64.sh` as your desktop user.
Use a graphical Linux system with glibc, Chromium libraries, user namespace
sandbox support and an unlocked Secret Service keyring. Python, Tk and all
Python dependencies are bundled. Use `sh GitGetIt-linux-x64.sh --verify`
to check the archive without installing.

Open GitGetIt in the applications menu or run `~/.local/bin/gitgetit`.
The app lives in `$XDG_DATA_HOME/opt/gitgetit`, which defaults to
`~/.local/share/opt/gitgetit`. Its menu entry is in
`$XDG_DATA_HOME/applications/gitgetit.desktop`.

### Uninstall on Linux

Quit GitGetIt, then run `gitgetit --uninstall` (or
`~/.local/bin/gitgetit --uninstall` if that directory is outside your PATH).
You can also run `sh GitGetIt-linux-x64.sh --uninstall` with the new installer
to remove an earlier standalone installation. Use the same desktop account
and data directory you used for installation. Do not use sudo.

Check the displayed path and type `y` to remove the app directory, launcher,
and original desktop entry. Press Enter to cancel. The issue cache, preferences
and keyring entries stay on the device. Log out before quitting if you want
to clear your GitHub session.

## macOS on Apple silicon and Intel

Open the built `GitGetIt-macos-arm64.dmg` on Apple silicon or
`GitGetIt-macos-x64.dmg` on Intel. Drag GitGetIt into Applications.
The app includes Electron and the frozen backend. Builds use an ad hoc
signature. Apple Gatekeeper may block distribution without Developer ID
signing and notarization.

## GitHub Actions

The [workflow](../.github/workflows/standalone.yml) fetches `main` from
`git-get-it/gitgetit-frontend` and `git-get-it/gitgetit-backend` into separate
folders. Push the Electron launcher with bundled worker support to the
frontend repository before starting a build.

If both source repositories are public, no extra token is needed. If either
is private, create an Actions secret named `SOURCE_REPOS_TOKEN` in the
packaging repository. Use a fine-grained token with read-only Contents access
to the two source repositories.

1. Open [Standalone Linux and macOS installers](https://github.com/git-get-it/gitgetit-installer/actions/workflows/standalone.yml) in the [packaging repository](https://github.com/git-get-it/gitgetit-installer).
2. Choose **Run workflow** and enter the public GitHub App client ID for Device Flow.
   Never enter a client secret or access token in this field.
3. Once the jobs pass, download the Linux x64, macOS arm64 and macOS x64
   artifacts from the run summary. Each contains an installer and its checksum.

Windows setup is built locally. The workflow does not publish a release.

## Rebuild and test

For a source build, first [check out both application repositories](../README.md#repository-layout).
Run the commands below from the packaging repository root. The build machine
needs internet access to fetch dependencies.

For a local build without a checkout, extract
`build/GitGetIt-native-build-kit.zip` on the target machine, enter the
extracted `GitGetIt` folder and run `sh build.sh`. Use Node 24 with npm,
Python 3.12 with Tk and venv, and internet access. The script builds the
installer for that machine in `installers/`. Set `GITGETIT_BUILD_PYTHON`
to the Python executable if needed. Regenerate the kit on Windows with
`python installers/make_kit.py` using the verified Windows release ZIP.
This developer kit contains source code and the public app ID.

- On Windows, rebuild the Windows ZIP and checksum in `release/` if the app
  has changed. Run `.\installers\build-windows.ps1` in PowerShell. It finds
  NSIS 3 in PATH, Program Files or Electron Builder's local cache. You can also
  pass `-Compiler` with the full path to `makensis.exe`.
- Run `python installers/verify_windows.py` on Windows. The test uses
  `/S /PORTABLE /D=...` in a temporary folder. It verifies installed files,
  server health, UI delivery and uninstall behavior. This mode skips registry
  and shortcut changes. Test those separately with the interactive wizard.
- On Linux x64 or macOS use Python 3.12 with Tk, a fresh virtual environment
  and Node 24. Set `GITHUB_CLIENT_ID` or use the public ID in `backend/app/.env`.
  Run these commands from the project root.

```sh
npm ci --prefix frontend
node frontend/node_modules/electron/install.js
npm run build --prefix frontend
python -m pip install -r packaging/requirements-linux.txt 'pyinstaller>=6.12,<7'
python installers/build_unix.py
```

The native build checks the bundled key prompt and local server, serves the
UI using a temporary database, and verifies the resulting archive or disk
image. Before distribution, test opening the app offline on a clean desktop.
Transfer the Linux self-extracting script as a binary file.
