# GitGetIt for Linux x86-64

Extract the archive and run `./launch.sh` in the extracted directory as your desktop user. Keep the directory together. Do not launch the Electron binary directly.

Use a graphical Linux system with glibc, standard Chromium desktop libraries, user namespace sandbox support, an unlocked Secret Service keyring and Python 3.12 or newer with venv, pip and Tk. On Ubuntu 24.04 with GNOME, install missing Python components with `sudo apt install python3-venv python3-tk`. The first run needs internet access to create a Python environment in your user data directory. No Node or npm installation is required.

Use **Continue with GitHub**, then enter the one-time code at GitHub. Confirm the account, choose a repository and sync. Manage GitHub App access if a repository is missing. Sign-in uses Device Flow. Set GITHUB_CLIENT_ID and GITHUB_APP_SLUG to override the app configuration if using your own GitHub App. The client ID is public. Never use a client secret in its place.

On the Issues tab choose **Categorize issues** to group issues by subject. Click a topic to inspect its members. The next launch restores the saved groups. When synced titles, labels or description excerpts change, GitGetIt refreshes the groups automatically.

**Find duplicates** shows possible matches and their scores. A shared topic alone does not establish that two reports are duplicates. If there are no matches, try a broader search. If you have configured cloud or Ollama embeddings, you can switch to local search in the issue dialog.

**Run triage** classifies one issue or a batch, suggests labels and checks for duplicates. The default built-in rules work offline. Labels, issue type, priority and severity are estimates. Only AI providers offer reply drafts and scheduled classification.

In **AI settings**, select an installed local Ollama model or save a provider key using the system prompt. **Test connection** classifies a synthetic issue. Cloud services can charge for usage. Local TF-IDF search works without an AI key.

**Logout** removes the GitHub session from the system vault. Per-account provider keys and cached issues remain on the device. Closing the app stops the local API and scheduler.

If startup fails, run the launcher in a terminal to check Python, keyring and Chromium diagnostics. The application keeps Chromium sandboxing enabled.
