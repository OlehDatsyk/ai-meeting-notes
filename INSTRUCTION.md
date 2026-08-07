# INSTRUCTION.md - Complete Beginner's Installation Guide

This guide assumes no prior experience. Follow it top to bottom and you'll have AI Meeting
Notes running on your own computer, then deployed live on the internet.

---

## 1. Installing Python

AI Meeting Notes needs **Python 3.11 or newer** (3.13 recommended).

### Windows
1. Go to https://www.python.org/downloads/
2. Click the yellow "Download Python 3.x.x" button.
3. Run the installer. **Important:** check the box that says **"Add python.exe to PATH"**
   at the bottom of the first screen before clicking Install.
4. When it finishes, open **Command Prompt** (search "cmd" in the Start menu) and type:
   ```
   python --version
   ```
   You should see something like `Python 3.13.0`. If you see an error, restart your
   computer and try again.

### macOS
1. The easiest way is with [Homebrew](https://brew.sh). Open **Terminal** (search
   "Terminal" in Spotlight) and paste:
   ```
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
   ```
2. Once Homebrew is installed, run:
   ```
   brew install python
   ```
3. Verify with:
   ```
   python3 --version
   ```

---

## 2. Installing Git

Git lets you download ("clone") the project and, later, push it to GitHub.

### Windows
1. Download the installer from https://git-scm.com/download/win
2. Run it, accepting the default options.
3. Open Command Prompt and check:
   ```
   git --version
   ```

### macOS
1. Open Terminal and run:
   ```
   brew install git
   ```
2. Verify with:
   ```
   git --version
   ```

---

## 3. Installing Visual Studio Code

VS Code is a free code editor that makes editing this project much easier.

1. Download from https://code.visualstudio.com/
2. Run the installer with default options.
3. Open VS Code, then **File > Open Folder**, and select the `ai-meeting-notes` folder once
   you've downloaded the project (next step).

---

## 4. Getting the Project

If you received this project as a ZIP file, extract it anywhere (e.g. your Desktop).

If you're cloning from GitHub instead:
```
git clone https://github.com/your-username/ai-meeting-notes.git
cd ai-meeting-notes
```

---

## 5. Creating a Virtual Environment

A virtual environment keeps this project's Python packages separate from everything else
on your computer. From inside the `ai-meeting-notes` folder:

### Windows (Command Prompt)
```
python -m venv venv
venv\Scripts\activate
```

### macOS / Linux (Terminal)
```
python3 -m venv venv
source venv/bin/activate
```

You'll know it worked because your terminal prompt now starts with `(venv)`.

> Tip: you need to run the "activate" command every time you open a new terminal window to
> work on this project. The `Start App.bat` / `Start App (Mac).command` scripts do this for
> you automatically.

---

## 6. Installing Dependencies

With your virtual environment active:
```
pip install -r requirements.txt
```

This downloads FastAPI, Uvicorn, SQLAlchemy, the OpenAI SDK, and everything else the
project needs. It usually takes under a minute.

---

## 7. Setting Your API Key

AI Meeting Notes calls the OpenAI API to generate summaries and reports. You'll need your
own API key:

1. Go to https://platform.openai.com/api-keys and sign in (or create an account).
2. Click **Create new secret key**, name it, and copy the key (it starts with `sk-`). You
   won't be able to see it again, so keep it somewhere safe temporarily.
3. Add billing details under **Settings > Billing** if you haven't already - the API is
   pay-as-you-go and is not covered by a ChatGPT Plus subscription.

Now configure the project:

1. In the `ai-meeting-notes` folder, find `.env.example`.
2. Make a copy of it named exactly `.env` (no `.example` at the end).
   - Windows: `copy .env.example .env`
   - macOS: `cp .env.example .env`
3. Open `.env` in VS Code and replace:
   ```
   OPENAI_API_KEY=sk-your-openai-api-key-here
   ```
   with your real key, e.g.:
   ```
   OPENAI_API_KEY=sk-abc123...
   ```
4. Save the file.

> The app works without a key too - you can upload transcripts, see instant statistics,
> search history, and export files. Only AI analysis and smart report generation require a
> key.

---

## 8. Running Locally

With your virtual environment still active:
```
uvicorn app:app --reload
```

You should see:
```
Uvicorn running on http://127.0.0.1:3002
```

Open that address in your browser. You're running AI Meeting Notes locally!

**Or use the one-click scripts** (they handle steps 5-8 automatically every time):
- Windows: double-click `Start App.bat`
- macOS: double-click `Start App (Mac).command`
  - First time only, you may need to allow it to run: right-click the file, choose
    **Open**, and confirm. Or run `chmod +x "Start App (Mac).command"` in Terminal once.

To stop the server, press `Ctrl+C` in the terminal window.

---

## 9. Deploying to Render

1. Create a free account at https://render.com
2. Push your project to a GitHub repository (see step 11 below if you haven't done this
   before).
3. In the Render dashboard, click **New > Blueprint**, connect your GitHub account, and
   select your `ai-meeting-notes` repository. Render reads `render.yaml` automatically.
4. When asked for the `OPENAI_API_KEY` environment variable, paste your real key.
5. Click **Apply**. Render will install dependencies and start the app - this takes a few
   minutes the first time.
6. Once it says "Live", click the URL at the top of the service page to open your app.

---

## 10. Deploying to Railway

1. Create a free account at https://railway.app
2. Click **New Project > Deploy from GitHub repo** and select your repository. Railway
   reads `railway.json` automatically.
3. Click your new service, go to the **Variables** tab, and add `OPENAI_API_KEY` with your
   real key.
4. Railway will build and deploy automatically. Once it's done, go to **Settings >
   Networking > Generate Domain** to get a public URL.

---

## 11. (Optional) Pushing to GitHub

If you'd like this project on GitHub (useful for Render/Railway deployment and for your
portfolio):

```
git init
git add .
git commit -m "Initial commit: AI Meeting Notes"
git branch -M main
git remote add origin https://github.com/your-username/ai-meeting-notes.git
git push -u origin main
```

Replace `your-username` with your actual GitHub username, and make sure you've created an
empty repository named `ai-meeting-notes` on GitHub first (green "New" button on
https://github.com).

---

## Troubleshooting

**"python is not recognized as an internal or external command" (Windows)**
Python wasn't added to PATH during installation. Reinstall Python and make sure to check
"Add python.exe to PATH", or search "Environment Variables" in the Start menu and add your
Python install folder manually.

**"pip: command not found"**
Use `python -m pip install -r requirements.txt` (or `python3 -m pip ...` on macOS) instead.

**Port 3002 already in use**
Another program is using that port. Run on a different port:
```
uvicorn app:app --reload --port 8001
```

**"AI analysis is not configured" error in the app**
Your `.env` file is missing, or `OPENAI_API_KEY` still has the placeholder value. Re-check
step 7.

**File upload fails with "Unsupported file type"**
Only `.txt`, `.md`, `.markdown`, `.docx`, and `.pdf` files are supported.

**AI analysis fails with an authentication or quota error**
Double-check your API key is correct and that your OpenAI account has billing enabled and
available credit.

**Changes to templates or CSS aren't showing up**
Hard-refresh your browser (Ctrl+Shift+R / Cmd+Shift+R) to bypass the cache.

**Still stuck?**
Check the terminal window running `uvicorn` - error messages there almost always explain
exactly what went wrong.
