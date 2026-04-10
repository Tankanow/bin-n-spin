#!/usr/bin/env python3
# /// script
# dependencies = [
#   "spotipy",
#   "requests",
#   "beautifulsoup4",
#   "typer",
#   "rich",
# ]
# ///
"""
NPR New Music Friday → Spotify Playlist Builder

Scrapes NPR's New Music Friday page, extracts album lists for each
section (Starting Five, Lightning Round, Dora's Corner, Long List),
searches Spotify for each album, and creates playlists with
tracks 1, 4, 7 + the most popular track from each album.
"""

import os
import re
import json
from typing import Optional

import requests
from bs4 import BeautifulSoup
import spotipy
from spotipy.oauth2 import SpotifyOAuth
import typer

# ── Configuration ──────────────────────────────────────────────────────────────

NPR_INDEX_URL = "https://www.npr.org/sections/allsongs/606254804/new-music-friday"
SCOPES = "playlist-modify-public playlist-modify-private"
REDIRECT_URI = "http://127.0.0.1:8888/callback"
PICK_POSITIONS = [1, 4, 7]

SECTION_NAMES = {
    "the starting five": "Starting Five",
    "starting five": "Starting Five",
    "the starting 5": "Starting Five",
    "starting 5": "Starting Five",
    "the lightning round": "Lightning Round",
    "lightning round": "Lightning Round",
    "dora's corner": "Dora's Corner",
    "doras corner": "Dora's Corner",
    "the long list": "Long List",
    "long list": "Long List",
}

HEADERS = {
    "User-Agent": "NPR-Music-Friday-Playlist-Builder/1.0",
}

ALBUM_EMOJIS = {"🎵", "⚡", "💿"}

# ── Typer app ─────────────────────────────────────────────────────────────────

app = typer.Typer(
    name="npr-playlist-builder",
    help=(
        "Build Spotify playlists from NPR's New Music Friday.\n\n"
        "Scrapes the latest (or a specific) NPR New Music Friday article, "
        "parses each section (Starting Five, Lightning Round, Dora's Corner, "
        "Long List), and creates a Spotify playlist per section with tracks "
        "1, 4, 7 + the most popular track from each album.\n\n"
        "Requires SPOTIPY_CLIENT_ID and SPOTIPY_CLIENT_SECRET env vars "
        "(or use --env-file .env with uv run)."
    ),
    no_args_is_help=False,
    rich_markup_mode="rich",
)


# ── NPR Scraper ──────────────────────────────────────────────────────────────

def fetch_latest_article_url():
    """Fetch the NPR index page and return (article_url, date_str) for the most recent edition."""
    typer.echo("🌐 Fetching NPR New Music Friday index...")
    resp = requests.get(NPR_INDEX_URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"]
        if "new-music-friday" in href and re.search(r"/\d{4}/\d{2}/\d{2}/", href):
            m = re.search(r"/(\d{4})/(\d{2})/(\d{2})/", href)
            if m:
                date_str = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
                url = href if href.startswith("http") else f"https://www.npr.org{href}"
                typer.echo(f"   📰 Found: {a_tag.get_text(strip=True)}")
                typer.echo(f"   📅 Date: {date_str}")
                return url, date_str

    raise typer.BadParameter("Could not find a New Music Friday article on the NPR index page.")


def _extract_album_from_tag(tag):
    """Extract artist and album title from a <p> or <li> tag containing an <em>."""
    em = tag.find("em")
    if not em:
        return None

    album_title = em.get_text(strip=True)
    if not album_title:
        return None

    before_em = ""
    for child in tag.children:
        if child == em:
            break
        if hasattr(child, "get_text"):
            before_em += child.get_text()
        else:
            before_em += str(child)

    before_em = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50]+", "", before_em).strip()
    before_em = before_em.strip("–—-•·,").strip()

    if "," in before_em:
        artist = before_em.rsplit(",", 1)[0].strip()
    else:
        artist = before_em.strip()

    if not artist:
        return None

    return {"artist": artist, "album": album_title}


def _p_is_album_entry(p_tag):
    """Check if a <p> tag is an album entry (starts with a music emoji)."""
    text = p_tag.get_text(strip=True)
    return text and text[0] in ALBUM_EMOJIS


def parse_article(url):
    """
    Parse an NPR New Music Friday article page.
    Returns list of (section_name, albums_list) tuples.
    """
    typer.echo(f"\n🌐 Fetching article: {url}")
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    headings = soup.find_all("h2", class_="edTag")
    sections = []

    for heading in headings:
        raw_name = heading.get_text(strip=True).lower()
        section_name = SECTION_NAMES.get(raw_name)
        if not section_name:
            for key, name in SECTION_NAMES.items():
                if key in raw_name:
                    section_name = name
                    break
        if not section_name:
            continue

        albums = []
        sibling = heading.find_next_sibling()
        while sibling:
            if sibling.name == "h2":
                break
            if sibling.name == "p" and _p_is_album_entry(sibling):
                entry = _extract_album_from_tag(sibling)
                if entry:
                    albums.append(entry)
            elif sibling.name == "ul":
                for li in sibling.find_all("li"):
                    if li.find("em"):
                        entry = _extract_album_from_tag(li)
                        if entry:
                            albums.append(entry)
            elif sibling.name == "div":
                for p in sibling.find_all("p"):
                    if _p_is_album_entry(p):
                        entry = _extract_album_from_tag(p)
                        if entry:
                            albums.append(entry)
                for ul in sibling.find_all("ul"):
                    for li in ul.find_all("li"):
                        if li.find("em"):
                            entry = _extract_album_from_tag(li)
                            if entry:
                                albums.append(entry)
            sibling = sibling.find_next_sibling()

        if albums:
            sections.append((section_name, albums))
            typer.echo(f"   📀 {section_name}: {len(albums)} albums")

    if not sections:
        raise typer.BadParameter(f"No sections found in article. Check the page structure at {url}")

    return sections


# ── Spotify Helpers ───────────────────────────────────────────────────────────

def get_spotify_client():
    """Authenticate with Spotify. Prompts for Client ID/Secret if not set."""
    client_id = os.environ.get("SPOTIPY_CLIENT_ID")
    client_secret = os.environ.get("SPOTIPY_CLIENT_SECRET")

    if not client_id:
        typer.echo("\n🎵 Spotify API Setup")
        typer.echo("=" * 50)
        typer.echo("Go to https://developer.spotify.com/dashboard")
        typer.echo("Create an app with redirect URI: http://localhost:8888/callback\n")
        client_id = typer.prompt("Client ID")
        client_secret = typer.prompt("Client Secret")

    auth_manager = SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=REDIRECT_URI,
        scope=SCOPES,
        open_browser=True,
    )
    sp = spotipy.Spotify(auth_manager=auth_manager)
    user = sp.current_user()
    typer.echo(f"\n✅ Logged in as: {user['display_name']} ({user['id']})\n")
    return sp, user["id"]


def search_album(sp, artist, album_name):
    """Search for an album on Spotify. Returns album ID or None."""
    query = f'album:"{album_name}" artist:"{artist}"'
    results = sp.search(q=query, type="album", limit=5)
    items = results["albums"]["items"]

    if not items:
        query = f"{artist} {album_name}"
        results = sp.search(q=query, type="album", limit=5)
        items = results["albums"]["items"]

    if not items:
        return None

    for item in items:
        album_artists = [a["name"].lower() for a in item["artists"]]
        if artist.lower() in " ".join(album_artists):
            return item["id"]

    return items[0]["id"]


def get_track_picks(sp, album_id, positions=PICK_POSITIONS):
    """
    Get specific tracks by position + the most popular track.
    Returns list of track URIs (deduplicated).
    """
    all_tracks = []
    results = sp.album_tracks(album_id, limit=50)
    all_tracks.extend(results["items"])
    while results["next"]:
        results = sp.next(results)
        all_tracks.extend(results["items"])

    if not all_tracks:
        return []

    picked_uris = []
    picked_ids = set()

    for pos in positions:
        idx = pos - 1
        if 0 <= idx < len(all_tracks):
            track = all_tracks[idx]
            if track["id"] not in picked_ids:
                picked_uris.append(track["uri"])
                picked_ids.add(track["id"])

    track_ids = [t["id"] for t in all_tracks if t["id"]]
    if track_ids:
        full_tracks = []
        for i in range(0, len(track_ids), 50):
            batch = track_ids[i:i+50]
            full_tracks.extend(sp.tracks(batch)["tracks"])

        most_popular = max(full_tracks, key=lambda t: t.get("popularity", 0) if t else 0)
        if most_popular and most_popular["id"] not in picked_ids:
            picked_uris.append(most_popular["uri"])
            picked_ids.add(most_popular["id"])

    return picked_uris


def create_playlist(sp, user_id, name, description=""):
    """Create a new playlist and return its ID."""
    playlist = sp.user_playlist_create(
        user_id, name, public=True, description=description,
    )
    return playlist["id"]


def add_tracks_to_playlist(sp, playlist_id, track_uris):
    """Add tracks to a playlist in batches of 100."""
    for i in range(0, len(track_uris), 100):
        batch = track_uris[i:i+100]
        sp.playlist_add_items(playlist_id, batch)


# ── Commands ──────────────────────────────────────────────────────────────────

@app.command()
def build(
    url: Optional[str] = typer.Argument(
        None,
        help="URL of a specific NPR New Music Friday article. If omitted, auto-detects the latest.",
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", "-n",
        help="Preview which playlists and albums would be created without touching Spotify.",
    ),
    positions: str = typer.Option(
        "1,4,7",
        "--positions", "-p",
        help="Comma-separated track positions (1-indexed) to pick from each album.",
    ),
):
    """
    Scrape NPR New Music Friday and build Spotify playlists.

    By default, fetches the most recent edition. Pass a URL to target a
    specific week. Use --dry-run to preview without creating anything.

    \b
    Examples:
      uv run --env-file .env npr_playlist_builder.py
      uv run --env-file .env npr_playlist_builder.py --dry-run
      uv run --env-file .env npr_playlist_builder.py https://www.npr.org/2026/04/10/...
      uv run --env-file .env npr_playlist_builder.py -n -p 1,3,5
    """
    # Parse track positions
    pick_positions = [int(p.strip()) for p in positions.split(",")]

    # Determine article source
    if url:
        article_url = url
        m = re.search(r"/(\d{4})/(\d{2})/(\d{2})/", article_url)
        playlist_date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else "unknown"
        typer.echo(f"📌 Using provided URL: {article_url}")
    else:
        article_url, playlist_date = fetch_latest_article_url()

    sections = parse_article(article_url)

    if dry_run:
        typer.echo(f"\n{'='*60}")
        typer.echo("🏜️  DRY RUN — no playlists will be created")
        typer.echo(f"{'='*60}")
        for section_name, albums in sections:
            playlist_name = f"{playlist_date} {section_name}"
            typer.echo(f"\n   📀 {playlist_name} ({len(albums)} albums)")
            for entry in albums:
                typer.echo(f"      • {entry['artist']} — {entry['album']}")
        total = sum(len(a) for _, a in sections)
        typer.echo(f"\n   📊 Total: {len(sections)} playlists, {total} albums")
        typer.echo(f"   🎯 Track positions: {pick_positions} + most popular")
        raise typer.Exit()

    sp, user_id = get_spotify_client()
    results_summary = []

    for section_name, albums in sections:
        playlist_name = f"{playlist_date} {section_name}"
        typer.echo(f"\n{'='*60}")
        typer.echo(f"📀 Creating playlist: {playlist_name}")
        typer.echo(f"{'='*60}")

        description = (
            f"NPR New Music Friday {section_name} — {playlist_date}. "
            f"Tracks {', '.join(str(p) for p in pick_positions)} + most popular from each album."
        )
        playlist_id = create_playlist(sp, user_id, playlist_name, description)
        typer.echo(f"   ✅ Playlist created: {playlist_name}")

        all_track_uris = []
        found = 0
        missed = []

        for entry in albums:
            artist = entry["artist"]
            album_name = entry["album"]
            typer.echo(f"\n   🔍 Searching: {artist} — {album_name}... ", nl=False)

            album_id = search_album(sp, artist, album_name)
            if not album_id:
                typer.echo("❌ NOT FOUND")
                missed.append(f"{artist} — {album_name}")
                continue

            track_uris = get_track_picks(sp, album_id, positions=pick_positions)
            if track_uris:
                all_track_uris.extend(track_uris)
                typer.echo(f"✅ {len(track_uris)} tracks")
                found += 1
            else:
                typer.echo("⚠️  No tracks available")
                missed.append(f"{artist} — {album_name}")

        if all_track_uris:
            add_tracks_to_playlist(sp, playlist_id, all_track_uris)

        summary = {
            "playlist": playlist_name,
            "playlist_id": playlist_id,
            "albums_found": found,
            "albums_missed": len(missed),
            "total_tracks": len(all_track_uris),
            "missed": missed,
        }
        results_summary.append(summary)

        typer.echo(f"\n   📊 {found}/{len(albums)} albums found, {len(all_track_uris)} tracks added")
        if missed:
            typer.echo(f"   ⚠️  Missed: {', '.join(missed)}")

    # Final summary
    typer.echo(f"\n\n{'='*60}")
    typer.echo("🎉 DONE! Summary:")
    typer.echo(f"{'='*60}")
    for s in results_summary:
        typer.echo(f"\n   🎵 {s['playlist']}")
        typer.echo(f"      Albums: {s['albums_found']}/{s['albums_found'] + s['albums_missed']}  |  Tracks: {s['total_tracks']}")
        if s["missed"]:
            typer.echo(f"      Missed: {', '.join(s['missed'])}")

    summary_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "playlist_data.json")
    with open(summary_path, "w") as f:
        json.dump({
            "date": playlist_date,
            "playlists": [
                {"name": s["playlist"], "id": s["playlist_id"], "tracks": s["total_tracks"]}
                for s in results_summary
            ],
        }, f, indent=2)
    typer.echo(f"\n   📁 Playlist data saved to {summary_path}")
    typer.echo(f"\n   💡 Note: Spotify API can't create folders.")
    typer.echo(f"      Manually drag these playlists into your 'NPR New Music Friday' folder.")


@app.command()
def scrape(
    url: Optional[str] = typer.Argument(
        None,
        help="URL of a specific NPR New Music Friday article. If omitted, auto-detects the latest.",
    ),
):
    """
    Scrape and print album data without creating Spotify playlists.

    Useful for inspecting what the parser finds before committing to
    playlist creation. No Spotify credentials required.

    \b
    Examples:
      uv run npr_playlist_builder.py scrape
      uv run npr_playlist_builder.py scrape https://www.npr.org/2026/04/10/...
    """
    if url:
        article_url = url
        m = re.search(r"/(\d{4})/(\d{2})/(\d{2})/", article_url)
        playlist_date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else "unknown"
        typer.echo(f"📌 Using provided URL: {article_url}")
    else:
        article_url, playlist_date = fetch_latest_article_url()

    sections = parse_article(article_url)

    typer.echo(f"\n{'='*60}")
    typer.echo(f"📋 Scraped: {playlist_date}")
    typer.echo(f"{'='*60}")
    for section_name, albums in sections:
        typer.echo(f"\n   [{section_name}] ({len(albums)} albums)")
        for entry in albums:
            typer.echo(f"      {entry['artist']} — {entry['album']}")
    total = sum(len(a) for _, a in sections)
    typer.echo(f"\n   📊 Total: {len(sections)} sections, {total} albums")


if __name__ == "__main__":
    app()
