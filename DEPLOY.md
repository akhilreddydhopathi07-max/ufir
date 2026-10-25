# DEPLOY — putting the u-FIR dashboard online (Streamlit Community Cloud)

This puts the **dashboard** (`src/ui/app.py`) on a public or private web address such as `https://ufir-cittaai.streamlit.app`.
It needs no pipeline run, no database setup and no secrets: on a fresh clone the app finds no `data/ufir.db` and uses the
prebuilt demo store `demo/ufir_demo.db.gz` (synthetic data only). Officer decisions work in the hosted demo, but they are saved
to a temporary copy that resets every 24 hours and whenever the app restarts — the app says so on screen.

The REST API (`src/api`) is not hosted by Community Cloud (it only runs Streamlit apps); run it locally with
`uvicorn src.api.main:app` when you want to show `/docs`.

What you need: a GitHub account, about 15 minutes, and this folder (`C:\Users\User\Desktop\ap-hackathon`).

---

## 0. Before you push — 1-minute check

The repository is already set up so that private or bulky files stay on your computer:

| Stays on your computer (git-ignored) | Goes to GitHub |
|---|---|
| `data/ufir.db` (the full working store), any `*.db` | `demo/ufir_demo.db.gz` (6 MB, synthetic demo store) |
| `.env`, `.env.*` (except `.env.example`), `.streamlit/secrets.toml` | code, tests, reports, proposal, `data/raw_documents` (synthetic) |
| `Claude outputs/`, `__pycache__/`, `.pytest_cache/`, `.venv/` | `.streamlit/config.toml` (theme only — no secrets) |

Note: two old diagram drafts (`Claude outputs/architecture.png`, `architecture-simple.png`) were committed in P4/P5, before the
folder was ignored. From P9b they are no longer tracked, but they remain inside those older commits and will be visible in the
history on GitHub. They are architecture drafts, not data or credentials.

To double-check, open the folder in a terminal (section 1, option B, step 4) and run:

```
git status
git ls-files | findstr /I /L "ufir.db .env secrets Claude"
git ls-files demo
```

`git status` should say "nothing to commit, working tree clean"; the second command should print only `.env.example`; the third
only `demo/ufir_demo.db.gz`.

---

## 1. Create the GitHub repository and push this folder

Pick **one** of the two options. Option A needs no command line.

### Option A — GitHub Desktop (recommended on Windows)

1. Download and install GitHub Desktop from **desktop.github.com**. Open it and click **Sign in to GitHub.com**; sign in in the browser window that opens and click **Authorize desktop**.
2. In GitHub Desktop: **File → Add local repository…** → click **Choose…** → select `C:\Users\User\Desktop\ap-hackathon` → **Add repository**.
   - If it says the folder is "owned by someone else" / "unsafe", click the offered fix (it adds the folder to git's safe list), or run once in a terminal: `git config --global --add safe.directory C:/Users/User/Desktop/ap-hackathon`.
3. Check the **Changes** tab on the left. It should say **No local changes** (everything is committed). If it lists hundreds of files you did not touch, they are line-ending noise from Windows — do **not** commit them; close GitHub Desktop and run `git config core.autocrlf false` inside the folder, then reopen.
4. Click **Publish repository** (top bar).
   - **Name:** `ap-hackathon` (or `ufir-prototype`).
   - **Description:** `u-FIR prototype — AP Prohibition & Excise (synthetic data)`.
   - **Keep this code private:** tick it for a private repository, untick for public (see section 3 for what private means for the app).
   - Click **Publish repository**.
5. Open **Repository → View on GitHub**. In the browser, confirm you can see `src/`, `demo/ufir_demo.db.gz`, `DEPLOY.md`, and that there is **no** `data/ufir.db` and **no** `Claude outputs` folder.

### Option B — website + command line (Git for Windows)

1. Go to **github.com**, sign in, click **+** (top right) → **New repository**.
2. Fill in:
   - **Owner:** your account (or the CittaAI organisation if you have admin rights there).
   - **Repository name:** `ap-hackathon`.
   - **Public** or **Private** (see section 3).
   - Leave **Add a README file** unticked, **.gitignore: None**, **License: None** — the repository must start empty.
3. Click **Create repository**. Copy the HTTPS address shown, e.g. `https://github.com/<your-user>/ap-hackathon.git`.
4. Open the project folder in File Explorer, right-click an empty area → **Open Git Bash here** (or **Open in Terminal**), and run:

```
git remote add origin https://github.com/<your-user>/ap-hackathon.git
git branch -M main
git push -u origin main
```

5. The first push opens a browser window from Git Credential Manager — choose **Sign in with your browser** and click **Authorize**. When the push finishes, refresh the GitHub page and do the same check as Option A, step 5.

Later updates: commit as usual, then `git push` (or **Push origin** in GitHub Desktop). The hosted app updates itself within a minute.

---

## 2. Deploy on Streamlit Community Cloud

1. Go to **share.streamlit.io** → **Continue to sign-in** → **Continue with GitHub** → sign in to GitHub and click **Authorize streamlit**.
   - First time only: fill in the account form and click **I accept**.
2. If the top-left corner shows a **Workspaces** warning, click it → **Connect GitHub account** → **Authorize streamlit**.
3. **Private repository only:** click your GitHub username (top left) → **Settings** → **Linked accounts** → under **Source control** click **Connect here** → **Authorize streamlit**. (Without this step Community Cloud cannot see private repositories.)
4. Click **Create app** (top right) → **Yup, I have an app.**
5. Fill in the form:
   - **Repository:** `<your-user>/ap-hackathon`
   - **Branch:** `main`
   - **Main file path:** `src/ui/app.py`
   - **App URL (optional):** a short subdomain, e.g. `ufir-cittaai` → the app will live at `https://ufir-cittaai.streamlit.app`
6. Click **Advanced settings**:
   - **Python version:** choose **3.12** (the version the hosted app was tested with). Community Cloud takes the version **only** from this dropdown — it ignores `runtime.txt` (kept in the repo just to document the version). Changing it later means deleting and redeploying the app.
   - **Secrets:** leave empty — the app uses none.
   - Click **Save**.
7. Click **Deploy**. The build log appears on the right; the first build takes a few minutes. Community Cloud installs the packages from `src/ui/requirements.txt` automatically (a requirements file next to the main file wins over the one at the repository root, which is for the full pipeline).
8. When the app opens, check the seven screens from the sidebar: **Search, Case, Person, Networks, Hotspot map, Review queue, Audit log**. Under the blue banner you should see the yellow line "Demo on synthetic data. Decisions you record are saved to a temporary copy that resets every 24 hours…".

### Looking after the hosted app

- **Reset the demo data now** (e.g. before recording the video or before judges look): open the app → **Manage app** (bottom right) → **⋮** at the bottom of the log panel → **Reboot app** (or, in your workspace, the app's **⋮** → **Reboot**). Rebooting starts a fresh copy of the demo store.
- **Sleeping:** an app with no visitors for 12 hours goes to sleep. Anyone opening it sees **Yes, get this app back up!** — click it and wait about a minute. Open the app yourself shortly before a review or demo.
- **Logs:** **Manage app** (bottom right) shows the logs if something fails.
- **Updating the demo data** after re-running the pipeline locally: `python3 -m src.demo_db build`, commit `demo/ufir_demo.db.gz`, push.
- **Telugu text** is drawn with the viewer's own fonts (Windows: Nirmala UI; Android/iOS: built in). The map tiles need internet access on the viewer's side.

---

## 3. If the repository is private

- An app deployed from a private repository is **private by default**: only you (and other developers with access to the repository) can open it.
- Community Cloud allows **one private app at a time** per workspace; a second private app needs the first to be made public or deleted.
- **To let judges or colleagues see a private app:** open the app → **Share** (top right) → type their e-mail → **Invite**. They get an e-mail link; they sign in with Google (if the address is a Google account) or with a one-time link sent by e-mail.
- **To make the app public without making the code public:** **Share** → **Make this app public**, or in your workspace the app's **⋮** → **Settings** → **Sharing** → **"This app is public and searchable"**. The repository stays private; only the running app is visible.
- For a hackathon submission link, a public app from a private repository is usually the simplest: anyone with the link can open it, nobody can browse the code.

---

## 4. Test it locally exactly as the cloud will run it

```
python -m venv .venv-hosted
.venv-hosted\Scripts\activate          (Git Bash / Linux / macOS: source .venv-hosted/bin/activate)
pip install -r src/ui/requirements.txt
set UFIR_DEMO=1                        (PowerShell: $env:UFIR_DEMO="1" · Git Bash / Linux / macOS: export UFIR_DEMO=1)
streamlit run src/ui/app.py
```

`UFIR_DEMO=1` makes the app use the demo store even though `data/ufir.db` exists on your computer, so you see what the hosted
app shows. Without it, the local app uses your full `data/ufir.db`.

P9b clone test (fresh clone, fresh Python 3.12 environment with only `src/ui/requirements.txt`, app run headless, all seven
screens opened in a browser): see PROGRESS.md.
