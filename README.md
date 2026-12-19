# GitGetIt packaging and installers

[Releases](https://github.com/git-get-it/gitgetit-installer/releases) · [GitHub Actions](https://github.com/git-get-it/gitgetit-installer/actions/workflows/standalone.yml) · [Installation guide](installers/README.md)

GitGetIt is a desktop app for organizing GitHub issues, finding duplicates,
and reviewing triage suggestions. This repository builds and tests its Windows,
Linux, and macOS installers. See the [installer guide](installers/README.md)
for platform requirements, installation steps, and local builds.

## Repository layout

GitGetIt uses three independent Git repositories. Commit each change in the
repository that owns the files.

| Repository | Local path | Contents |
| --- | --- | --- |
| [gitgetit-installer](https://github.com/git-get-it/gitgetit-installer) | Project root | Installer sources, packaging scripts, documentation, and GitHub Actions |
| [gitgetit-frontend](https://github.com/git-get-it/gitgetit-frontend) | `frontend/` | React interface and Electron desktop app |
| [gitgetit-backend](https://github.com/git-get-it/gitgetit-backend) | `backend/` | FastAPI worker, GitHub integration, storage, and tests |

For a fresh setup, clone the packaging repository first. If you already have
it, start in its root and clone only the source repositories you need.

```sh
git clone https://github.com/git-get-it/gitgetit-installer.git
cd gitgetit-installer
git clone https://github.com/git-get-it/gitgetit-frontend.git frontend
git clone https://github.com/git-get-it/gitgetit-backend.git backend
```

The root [`.gitignore`](.gitignore) excludes both checkouts, local credentials,
dependencies, and generated artifacts. Use `git -C frontend status` and
`git -C backend status` to check each source repository separately.
Keep `.github/`, `installers/`, `packaging/`, `.gitignore`, and `README.md` in
this repository. Upload the installers to GitHub Releases and compare each
asset’s SHA-256 digest with the matching build checksum before publishing.
Uploading separate `.sha256` files is optional.

## Build and release

To download a published installer, open [GitHub Releases](https://github.com/git-get-it/gitgetit-installer/releases)
and look under **Assets** for the filename matching your system.

| Target | Standalone installer |
| --- | --- |
| Windows x64 | `GitGetIt-Setup-windows-x64.exe` |
| Linux x64 | `GitGetIt-linux-x64.sh` |
| macOS Apple silicon | `GitGetIt-macos-arm64.dmg` |
| macOS Intel | `GitGetIt-macos-x64.dmg` |

Build on the target OS using the [build instructions](installers/README.md#rebuild-and-test).
The standalone installers include Electron, Python, and the backend dependencies.
GitHub sign-in, sync, and cloud AI still need internet access. The portable
Linux archive described below downloads dependencies on first launch.

The [Linux and macOS workflow](.github/workflows/standalone.yml) checks out
the `main` branch of both source repositories automatically. Push your changes
to the relevant source repository before [running the workflow](installers/README.md#github-actions).

## Start from source

GitGetIt runs a React interface and a FastAPI worker on the same loopback origin. The Electron main process starts a single worker on a system-assigned port and waits for GET /health. Its private stdin pipe stops the worker when the window closes.

Use Python 3.12 or newer with Tk and an OS credential vault. From the backend folder, create a virtual environment named `.venv`. Activate it, then install `requirements.txt` on Windows or `../packaging/requirements-linux.txt` on Linux and macOS. Set `GITHUB_CLIENT_ID` and `GITHUB_APP_SLUG` in `backend/app/.env` for a GitHub App with Device Flow enabled. See [backend setup](https://github.com/git-get-it/gitgetit-backend/blob/main/docs/setup.md) for the installation and permissions.

In frontend, run `npm ci` on your target OS and then `npm run electron:start`. Node dependencies contain platform-specific binaries. Do not copy node_modules between operating systems. Set GITGETIT_PYTHON to an absolute Python executable path to override the default backend environment.

To run the built interface without Electron, start `python desktop.py` from backend and open [GitGetIt](http://127.0.0.1:8000/ui/). The checked-in desktop entry point adds the current classifications endpoint and serves the built UI. The API-only launcher remains available separately. Development with browser hot reload uses the same Python process and `npm run dev` in frontend. Use the printed loopback URL.

## Using GitGetIt

1. Continue with GitHub. Enter the displayed one-time code on GitHub and wait for automatic sign-in.
2. Choose an installed repository and sync it. Use the access link if it is missing. The dashboard reads the account-scoped SQLite snapshot.
3. Use **Categorize issues** in Issues for clickable topic counts. The local grouping uses titles, labels and short description excerpts. It recognizes common subjects such as Login and falls back to project terms or Other. The SQLite cache is per account and repository. It refreshes when topic inputs change.
4. **Find duplicates** compares open and closed issues. Inspect the score and common terms. Try a broader search if there are no matches. Use the local option when an external embedding model is unavailable.
5. **Run triage** starts with built-in keyword rules, with no provider setup required. The issue dialog runs it on one report. Triage runs it on the selected issue state and saves the job results. To use a model instead, choose an AI provider in AI settings. In Electron the key prompt writes directly to the OS vault. In browser mode use the provider CLI shown in settings. Ollama uses a locally installed model.
6. Local search works without a provider key. Cloud requests require approval. Scheduled classification can send new and changed issues for an enabled repository until disabled.
7. Review matches from natural language or similarity search. Preview exact changes and approve on GitHub. Check History for outcomes and reversible actions. Recurring label, comment and assignment rules need a separate opt-in. Scheduled state changes stay in review.
8. Logout clears the local GitHub credential and pending flows. Cached issues and provider keys remain scoped to the account.

## Portable Windows archive

Extract the entire `release/GitGetIt-windows-x64.zip` archive and start `GitGetIt.exe`. The portable folder includes Python, Tk, the app dependencies and Electron. Keep the resources folder beside the executable. If the desktop window cannot start, run `Open in browser.cmd` and keep its console open. Close that session with Ctrl+C.

To rebuild on Windows, activate the backend virtual environment and build the frontend first. From the project root run `python packaging/windows.py` with Windows Electron installed in frontend/node_modules, or add `--electron-zip PATH` to use a local Electron win32-x64 distribution. The build reads the public GitHub App ID from backend/app/.env. Run `python packaging/verify_windows.py` to check the archive, embedded runtime and startup paths.

## Portable Linux archive

See [Linux instructions](packaging/README.md). The production bundle includes the Electron runtime and renderer. It installs its Python dependencies on first run. For a fresh Linux build, run `npm run build` in frontend and then `python packaging/linux.py` at the project root with a Linux x64 Electron distribution installed under frontend/node_modules/electron/dist. The optional `--electron PATH` flag accepts a separate Linux runtime. Use `--include-public-client-id` to package just the validated public GitHub App ID from backend/app/.env. Otherwise supply GITHUB_CLIENT_ID at launch.

Verify the archive with `python packaging/verify_linux.py release/GitGetIt-linux-x64.tar.gz` in the backend Python environment. This checks the checksum and Linux executables, starts the extracted API using local Python and verifies its UI and shutdown. A native desktop test still needs Linux.

## Tests

Run `python -m unittest discover -s tests` from backend. The desktop smoke test uses a temporary database and simulated external services. It never calls the real GitHub or model APIs. With a built UI, the backend environment and playwright-core installed, run `node frontend/tests/smoke.cjs` from the project root. Set CHROMIUM_PATH to a local Chromium executable or use Playwright's installed browser.
