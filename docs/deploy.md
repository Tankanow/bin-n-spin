# Deploy `bin-n-spin` to GitHub Pages

Runbook for publishing the CD flip-book player (`index.html`) as a shareable web app via [GitHub Pages](https://pages.github.com/).

## What gets deployed

Only the browser-side player: `index.html`. The Python playlist generators (`npr_playlist_builder.py`, and any future scripts) live in the same repo but are **not** served — they run on your machine to populate your Spotify account with playlists, which the player then reads back via the Spotify API.

| Part | File(s) | Runs where |
|------|---------|------------|
| **Spin** (player) | `index.html` | Deployed to GitHub Pages, runs in any browser |
| **Bin** (generators) | `npr_playlist_builder.py`, future scripts | Your local machine only |

Because the app is pure static HTML + a PKCE OAuth flow (no server secrets), it's a perfect fit for GitHub Pages. No Docker, no nginx, no CLI tools beyond `git`.

## Prerequisites

- A GitHub account
- `git` configured locally (you're already using it — this repo has commits)
- Optional: `gh` CLI for one-command repo creation (`brew install gh`)
- A Spotify Developer app — you'll need the Client ID. Dashboard: https://developer.spotify.com/dashboard

## First-time setup

### 1. Create the GitHub repo

**Option A — with `gh` CLI (fastest):**

```bash
gh repo create bin-n-spin --public --source=. --remote=origin --push
```

This creates the repo, sets the remote, and pushes `main` — one command.

**Option B — via the GitHub web UI:**

1. Go to https://github.com/new
2. Repository name: `bin-n-spin`
3. Visibility: **Public** (required for free GitHub Pages)
4. Don't initialize with README/gitignore/license — your local repo already has content
5. Create repository
6. Follow the "push an existing repository" instructions GitHub shows:
   ```bash
   git remote add origin git@github.com:<your-username>/bin-n-spin.git
   git branch -M main
   git push -u origin main
   ```

### 2. Enable GitHub Pages

1. On the repo page, go to **Settings → Pages**
2. Under **Build and deployment**, set:
   - **Source**: Deploy from a branch
   - **Branch**: `main`, folder `/ (root)`
3. Click **Save**
4. Wait ~1 minute. Refresh the Pages settings — it will show `Your site is live at https://<username>.github.io/bin-n-spin/`.

### 3. Register the Spotify redirect URI

**Required — OAuth will fail without this step.**

1. Open https://developer.spotify.com/dashboard
2. Click into the app whose Client ID you use (default hardcoded in `index.html` is `0cfef72344844c8fadb8137f7e72de32`)
3. **Settings → Edit → Redirect URIs**
4. Add: `https://<your-username>.github.io/bin-n-spin/` (include the trailing slash)
5. Click **Save**

> **Why the trailing slash matters**: the app computes its redirect URI at runtime via `window.location.href.split('?')[0].split('#')[0]`. Browsers normalize `/bin-n-spin` to `/bin-n-spin/` at the root. Spotify does exact-string matching, so the registered value must match character-for-character.

### 4. Verify

Visit `https://<your-username>.github.io/bin-n-spin/`.

- CD player UI should load
- Click **Connect to Spotify**, complete OAuth
- Playlist flip-book populates from your Spotify account
- Tracks play (requires Spotify Premium — the Web Playback SDK requires it)

## Subsequent deploys

```bash
git add index.html   # or whatever changed
git commit -m "tweak player"
git push
```

GitHub Pages auto-rebuilds on push. Updates are typically live within 30–60 seconds. No cold starts, no servers to restart.

## Sharing

Send people the URL: `https://<your-username>.github.io/bin-n-spin/`

Each user runs through their own Spotify OAuth flow on first visit. They need Spotify **Premium** for playback (Spotify's rule, not ours).

## Cost

Free forever on public repos.

## Troubleshooting

### "INVALID_CLIENT: Invalid redirect URI"

The URI registered in Spotify doesn't match what the browser is sending. Open DevTools → Network, find the `/authorize` request to Spotify, and read the `redirect_uri=` query parameter. Copy that exact string into the Spotify dashboard.

### Page shows 404

- Pages takes ~1 minute to build on first enable. Check **Settings → Pages** — it should show a green "live at..." message.
- If you pushed to a branch other than `main`, update the Pages source branch.

### Changes aren't showing up

- Check the **Actions** tab — the `pages build and deployment` workflow runs on every push. If it's still running, wait.
- Hard-refresh the browser (Cmd+Shift+R). The HTML is small and CDN-cached, but a hard refresh bypasses that.

### "I want the URL to be shorter" (e.g. no `/bin-n-spin/` suffix)

Two options:

1. **Rename the repo to `<your-username>.github.io`** — this makes it a "user site" served at `https://<your-username>.github.io/` (root). Only one such repo per account, though.
2. **Custom domain**: add a `CNAME` file to the repo containing your domain, then point your DNS at GitHub. See https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site.

**Don't forget**: any URL change means updating the Spotify redirect URI.

## Adding more generators

The `bin/` side of this monorepo will grow. New generator scripts (Pitchfork, Bandcamp, etc.) can live alongside `npr_playlist_builder.py` without affecting the deployed player — the player only reads finished playlists from Spotify and doesn't care how they were built.

Suggested future structure:

```
bin-n-spin/
├── index.html                   # the player (deployed to Pages)
├── bin/                         # playlist generators (local only)
│   ├── npr_new_music_friday.py
│   ├── pitchfork_best_new.py    # future
│   └── ...
├── docs/
│   └── deploy.md                # this file
└── .env                         # gitignored
```

## Architecture

```
┌─────────────────────────────────────┐
│   GitHub Pages CDN (HTTPS, free)    │
│                                     │
│   GET / → index.html (~50KB)        │
└──────────────┬──────────────────────┘
               │ HTTPS
               ▼
          ┌─────────┐      ┌───────────────────────┐
          │ Browser │ ◄──► │ Spotify Web API +     │
          │  React  │      │ Web Playback SDK      │
          └─────────┘      │ (PKCE OAuth in browser)│
                           └───────────────────────┘

┌──────────────────────────────────────┐
│ Your local machine (Python CLI)       │
│                                       │
│   uv run npr_playlist_builder.py     │
│     ↓ scrapes NPR, searches Spotify  │
│     ↓ creates playlists in your       │
│       Spotify account                │
└──────────────────────────────────────┘
```

The generators and the player are connected only through your Spotify account — scripts push playlists in, the player reads them out. No direct code coupling, no shared runtime.
