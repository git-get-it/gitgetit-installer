# GitGetIt

[Download GitGetIt](https://github.com/git-get-it/gitgetit-installer/releases) · [Installation guide](installers/README.md) · [Frontend](https://github.com/git-get-it/gitgetit-frontend) · [Backend](https://github.com/git-get-it/gitgetit-backend)

## About GitGetIt

GitGetIt is a desktop app for maintainers who need to decide which GitHub issues
to tackle first. It groups reports by topic, suggests priorities and labels,
and helps you check whether someone has already reported or fixed a problem.

**You can start without an AI key.** Built-in rules and local search work on
synced issues. Triage saves suggestions on your device. You can review the
evidence and decide which changes to send to GitHub.

## Get the app

To download a published installer, open [GitHub Releases](https://github.com/git-get-it/gitgetit-installer/releases)
and look under **Assets** for the filename matching your system.

| Target | Standalone installer |
| --- | --- |
| Windows x64 | `GitGetIt-Setup-windows-x64.exe` |
| Linux x64 | `GitGetIt-linux-x64.sh` |
| macOS Apple silicon | `GitGetIt-macos-arm64.dmg` |
| macOS Intel | `GitGetIt-macos-x64.dmg` |

The standalone installers include Electron, Python, and the backend dependencies.
GitHub sign-in, sync, and cloud AI still need internet access. The portable
Linux archive described below downloads dependencies on first launch.

## How it works

1. **Connect a repository.** Select **Continue with GitHub** and enter the one-time code in your browser. Choose a repository and click **Sync repository**. GitGetIt saves a local snapshot of open and closed issues, labels, and comments. Pull requests are excluded.
2. **Explore the backlog.** In **Issues**, click **Categorize issues** to group reports by topic. Select a topic to see its issues, or filter by state, label, category, and priority.
3. **Run triage.** Open one report or use the **Triage** tab to process a batch. Review the suggested type, priority, severity, labels, and explanation. The built-in rules leave unclear fields marked as unknown.
4. **Check related reports.** **Find duplicates** ranks possible matches across open and closed issues. Inspect the scores and shared terms, or use **Similar fixes** to look specifically for issues closed as completed. A match alone never closes an issue.
5. **Review a change.** With write access, you can label, assign, comment on, close, or reopen issues individually or in bulk. Choose **Preview change**, check the issue numbers, titles, and proposed edits, then select **Confirm on GitHub**. **History** shows outcomes and offers **Review undo** for supported changes.

### A login crash example

Suppose two reports arrive after a release. One says *Login crashes after
update (urgent)* and the other says *Sign-in fails after update*. Both appear
under **Login**. Open the first report and run triage with the built-in rules.

| Suggestion | Why |
| --- | --- |
| Bug, with the `bug` label | The title mentions a crash. |
| Major severity | A crash signals how seriously the problem affects users. |
| High priority | The title explicitly says *urgent*. |

Remove *urgent* from the first title and the rules still suggest major severity,
but leave priority unknown. That distinction helps you decide how soon to act.
Compare the two reports and their comments before deciding whether they describe
the same problem.

## Working with a larger backlog

- **Search and save views.** After triage, try `Show high-priority login bugs` in **Natural language** mode. Classification filters skip issues without a current prediction. For a recurring review, set the regular filters and choose **Save filters**.
- **Review patterns.** **Duplicate groups** shows clusters of possible matches. Use **Analyze** on a filtered view to see issue and comment counts, assignees, and mean time to close. Export the filtered issues as CSV or JSON.
- **Schedule routine work.** In **Automation**, schedule syncs while GitGetIt is open and preview rules based on labels or inactivity. Recurring label, assignment, and comment changes require explicit opt-in and can then run without further prompts. Closing and reopening always require review. Webhook refresh requires a separate relay.

## Local processing and optional AI

By default, GitGetIt uses keyword rules for classification and compares words
and word forms for duplicate detection. In **AI settings**, you can choose a
local Ollama model or configure OpenAI, Gemini, Claude, or OpenRouter for
classification and reply drafts. **Suggest reply** can flag missing information
and prepare an editable comment. Search and duplicate detection have a separate
model setting for semantic matching.

GitGetIt keeps synced data in a local SQLite database scoped to your account
and repository. The desktop app stores your GitHub session and saved provider
keys in the operating system's credential vault. **Logout** clears the GitHub
session but leaves cached issues and provider keys on the device.

Cloud features can send issue content, comments, or search queries to the
selected provider after approval. Enabling scheduled cloud classification
authorizes future syncs to send new or changed issue content until disabled.

## Report an installation problem

[Open an installer issue](https://github.com/git-get-it/gitgetit-installer/issues/new)
with your operating system, processor, GitGetIt version, steps to reproduce,
and the exact error. Remove tokens, API keys, and private repository details
from logs or screenshots before sharing them.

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

Build on the target OS using the [build instructions](installers/README.md#rebuild-and-test),
or run the Linux and macOS builds in [GitHub Actions](https://github.com/git-get-it/gitgetit-installer/actions/workflows/standalone.yml).
The [workflow](.github/workflows/standalone.yml) checks out
the `main` branch of both source repositories automatically. Push your changes
to the relevant source repository before [running the workflow](installers/README.md#github-actions).

## Start from source

GitGetIt runs a React interface and a FastAPI worker on the same loopback origin. The Electron main process starts a single worker on a system-assigned port and waits for GET /health. Its private stdin pipe stops the worker when the window closes.

Use Python 3.12 or newer with Tk and an OS credential vault. From the backend folder, create a virtual environment named `.venv`. Activate it, then install `requirements.txt` on Windows or `../packaging/requirements-linux.txt` on Linux and macOS. Set `GITHUB_CLIENT_ID` and `GITHUB_APP_SLUG` in `backend/app/.env` for a GitHub App with Device Flow enabled. See [backend setup](https://github.com/git-get-it/gitgetit-backend/blob/main/docs/setup.md) for the installation and permissions.

In frontend, run `npm ci` on your target OS and then `npm run electron:start`. Node dependencies contain platform-specific binaries. Do not copy node_modules between operating systems. Set GITGETIT_PYTHON to an absolute Python executable path to override the default backend environment.

To run the built interface without Electron, start `python desktop.py` from backend and open [GitGetIt](http://127.0.0.1:8000/ui/). The checked-in desktop entry point adds the current classifications endpoint and serves the built UI. The API-only launcher remains available separately. Development with browser hot reload uses the same Python process and `npm run dev` in frontend. Use the printed loopback URL.

## Portable Windows archive

Extract the entire `release/GitGetIt-windows-x64.zip` archive and start `GitGetIt.exe`. The portable folder includes Python, Tk, the app dependencies and Electron. Keep the resources folder beside the executable. If the desktop window cannot start, run `Open in browser.cmd` and keep its console open. Close that session with Ctrl+C.

To rebuild on Windows, activate the backend virtual environment and build the frontend first. From the project root run `python packaging/windows.py` with Windows Electron installed in frontend/node_modules, or add `--electron-zip PATH` to use a local Electron win32-x64 distribution. The build reads the public GitHub App ID from backend/app/.env. Run `python packaging/verify_windows.py` to check the archive, embedded runtime and startup paths.

## Portable Linux archive

See [Linux instructions](packaging/README.md). The production bundle includes the Electron runtime and renderer. It installs its Python dependencies on first run. For a fresh Linux build, run `npm run build` in frontend and then `python packaging/linux.py` at the project root with a Linux x64 Electron distribution installed under frontend/node_modules/electron/dist. The optional `--electron PATH` flag accepts a separate Linux runtime. Use `--include-public-client-id` to package just the validated public GitHub App ID from backend/app/.env. Otherwise supply GITHUB_CLIENT_ID at launch.

Verify the archive with `python packaging/verify_linux.py release/GitGetIt-linux-x64.tar.gz` in the backend Python environment. This checks the checksum and Linux executables, starts the extracted API using local Python and verifies its UI and shutdown. A native desktop test still needs Linux.

## Tests

Run `python -m unittest discover -s tests` from backend. The desktop smoke test uses a temporary database and simulated external services. It never calls the real GitHub or model APIs. With a built UI, the backend environment and playwright-core installed, run `node frontend/tests/smoke.cjs` from the project root. Set CHROMIUM_PATH to a local Chromium executable or use Playwright's installed browser.

## License

The installer repository is available under the [MIT License](LICENSE).
