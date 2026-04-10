#!/usr/bin/env python3
# /// script
# dependencies = [
#   "spotipy",
# ]
# ///
"""
NPR New Music Friday → Spotify Playlist Builder
=================================================
Reads the album list from NPR's New Music Friday (April 10, 2026),
searches Spotify for each album, and creates playlists with
tracks 1, 4, 7 + the most popular track from each album.

Setup:
  1. Go to https://developer.spotify.com/dashboard
  2. Create an app (any name). Set redirect URI to http://localhost:8888/callback
  3. Copy your Client ID and Client Secret
  4. Run:  python npr_playlist_builder.py
  5. On first run it will open a browser for Spotify login.

Requirements:
  pip install spotipy
"""

import os
import sys
import json
import spotipy
from spotipy.oauth2 import SpotifyOAuth

# ── Configuration ──────────────────────────────────────────────────────────────

PLAYLIST_DATE = "2026-04-10"
SCOPES = "playlist-modify-public playlist-modify-private"
REDIRECT_URI = "http://127.0.0.1:8888/callback"

# Track selection: pick tracks at these positions (1-indexed), plus the most popular
PICK_POSITIONS = [1, 4, 7]

# ── Album Data from NPR New Music Friday (April 10, 2026) ─────────────────────

STARTING_FIVE = [
    {"artist": "Ella Langley", "album": "Dandelion"},
    {"artist": "Tenille Townes", "album": "The Acrobat"},
    {"artist": "Wesley Joseph", "album": "Forever Ends Someday"},
    {"artist": "Brown Horse", "album": "Total Dive"},
    {"artist": "Juni Habel", "album": "Evergreen In Your Mind"},
]

LIGHTNING_ROUND = [
    {"artist": "Gracie and Rachel", "album": "If We Could, Would We"},
    {"artist": "Melanie Baker", "album": "Somebody Help Me, I'm Being Spontaneous!"},
    {"artist": "upsammy & Valentina Magaletti", "album": "Seismo"},
    {"artist": "Spirit Adrift", "album": "Infinite Illumination"},
    {"artist": "Drivin N Cryin", "album": "Crushing Flowers"},
]

DORAS_CORNER = [
    {"artist": "My New Band Believe", "album": "My New Band Believe"},
    {"artist": "Félicia Atkinson & Christina Vantzou", "album": "Reflections Vol. 3: Water Poems"},
    {"artist": "Mei Semones", "album": "Kurage"},
]

LONG_LIST = [
    # Pop
    {"artist": "Holly Humberstone", "album": "Cruel World"},
    # Classical
    {"artist": "~Nois", "album": "What is ~Nois"},
    {"artist": "Flore Laurentienne", "album": "Volume III"},
    {"artist": "Jonas Kaufmann", "album": "Magische Töne"},
    # Country/Folk/Americana
    {"artist": "Cactus Lee", "album": "Lee's Dream"},
    {"artist": "Marika Che", "album": "Bright Flame"},
    {"artist": "Rae Spoon", "album": "Assigned Country Singer At Birth"},
    {"artist": "Fantastic Cat", "album": "Cat Out of Hell"},
    # Electronic/Out There
    {"artist": "Rosa Pistola", "album": "Incorregible"},
    {"artist": "Alex Zhang Hungtai", "album": "Dras"},
    {"artist": "Emra Grid", "album": "Eleven Finns"},
    {"artist": "ESYA", "album": "Chasing Desire"},
    {"artist": "Fantastic Twins", "album": "Speicher 139"},
    {"artist": "Frost Children", "album": "SISTER (remixed)"},
    {"artist": "Fumitake Tamura", "album": "Mijin"},
    {"artist": "Guests", "album": "Common Domestic Bird"},
    {"artist": "Hoavi", "album": "Architectonics"},
    {"artist": "Mathilde Nobel", "album": "Wide Awake Open"},
    {"artist": "Nu Vision the band", "album": "The Seed"},
    {"artist": "PPP", "album": "Bborn Again"},
    {"artist": "Rachel Lime", "album": "STORIES"},
    {"artist": "Squarepusher", "album": "Kammerkonzert"},
    {"artist": "The Black Warhols", "album": "Famous For Fifteen Minutes"},
    {"artist": "Vanity Productions", "album": "The Vanity Project"},
    # Global
    {"artist": "ANSIEDAD1000", "album": "ABIZZZMO"},
    # Jazz
    {"artist": "Alicia Lázaro", "album": "There is no end to anything round"},
    {"artist": "Black Nile", "album": "Indigo Garden"},
    {"artist": "Club d'Elf", "album": "Loon & Thrush"},
    {"artist": "Judith Berkson", "album": "Thee They Thy"},
    # R&B/Soul
    {"artist": "Drunk", "album": "A Derby Spiritual"},
    {"artist": "Kumail", "album": "Mudbrown"},
    {"artist": "Les Imprimés", "album": "Fading Forward"},
    {"artist": "Tiwayo", "album": "Outsider"},
    {"artist": "Isaia Huron", "album": "Mr. Lovebomb"},
    # Rap/Hip-Hop
    {"artist": "WiFiGawd", "album": "Trap Or Die"},
    {"artist": "Skrilla", "album": "Z"},
    # Rock/Alt/Indie
    {"artist": "Wu Lyf", "album": "A Wave That Will Never Break"},
    {"artist": "Fishbone", "album": "In Your Face/Cover Your Face"},
    {"artist": "Scritti Politti", "album": "Songs To Remember"},
    {"artist": "Blue Hour", "album": "Selva LP"},
    {"artist": "Boko Yout", "album": "GUSTO"},
    {"artist": "Craig Wedren", "album": "The Dream Dreaming Deluxe"},
    {"artist": "El Ten Eleven", "album": "Nowhere Faster"},
    {"artist": "Frànçois & The Atlas Mountains", "album": "Halage"},
    {"artist": "Gnaw", "album": "Inside a Machine That's Glistening"},
    {"artist": "Gnod", "album": "Chronicles Of Gnowt"},
    {"artist": "Gregg Allman Band", "album": "Great As Ever: Live In Philadelphia '86"},
    {"artist": "Hannah Lew", "album": "Hannah Lew"},
    {"artist": "Jeffrey Lewis & The Voltage", "album": "Bad Wiring"},
    {"artist": "Joe Jackson", "album": "HOPE AND FURY"},
    {"artist": "Melvins & Napalm Death", "album": "Savage Imperial Death March"},
    {"artist": "Nic Panken", "album": "Near Divine or Merely Rhyme"},
    {"artist": "Pictish Trail", "album": "Life Slime"},
    {"artist": "Prism Shores", "album": "Softest Attack"},
    {"artist": "PUNCHBAG", "album": "I Am Obsessed"},
    {"artist": "Franck Carducci", "album": "Sheeple"},
    {"artist": "Sparkler", "album": "Glidewinder"},
    {"artist": "Stepmother", "album": "Absurdus Manifestus"},
    {"artist": "Steve Gunn", "album": "Shape of a Wave"},
    {"artist": "THE DHARMA CHAIN", "album": "Some Kind Of Pure State"},
    {"artist": "The Itch", "album": "It's The Hope That Kills You"},
]

SECTIONS = [
    ("Starting Five", STARTING_FIVE),
    ("Lightning Round", LIGHTNING_ROUND),
    ("Dora's Corner", DORAS_CORNER),
    ("Long List", LONG_LIST),
]


# ── Helpers ────────────────────────────────────────────────────────────────────

def get_spotify_client():
    """Authenticate with Spotify. Prompts for Client ID/Secret if not set."""
    client_id = os.environ.get("SPOTIPY_CLIENT_ID")
    client_secret = os.environ.get("SPOTIPY_CLIENT_SECRET")

    if not client_id:
        print("\n🎵 Spotify API Setup")
        print("=" * 50)
        print("Go to https://developer.spotify.com/dashboard")
        print("Create an app with redirect URI: http://localhost:8888/callback\n")
        client_id = input("Client ID: ").strip()
        client_secret = input("Client Secret: ").strip()

    auth_manager = SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=REDIRECT_URI,
        scope=SCOPES,
        open_browser=True,
    )
    sp = spotipy.Spotify(auth_manager=auth_manager)
    user = sp.current_user()
    print(f"\n✅ Logged in as: {user['display_name']} ({user['id']})\n")
    return sp, user["id"]


def search_album(sp, artist, album_name):
    """Search for an album on Spotify. Returns album ID or None."""
    # Try exact search first
    query = f'album:"{album_name}" artist:"{artist}"'
    results = sp.search(q=query, type="album", limit=5)
    items = results["albums"]["items"]

    if not items:
        # Fallback: looser search
        query = f"{artist} {album_name}"
        results = sp.search(q=query, type="album", limit=5)
        items = results["albums"]["items"]

    if not items:
        return None

    # Pick the best match (prefer exact artist match)
    for item in items:
        album_artists = [a["name"].lower() for a in item["artists"]]
        if artist.lower() in " ".join(album_artists):
            return item["id"]

    # Just return the first result
    return items[0]["id"]


def get_track_picks(sp, album_id, positions=PICK_POSITIONS):
    """
    Get specific tracks by position + the most popular track.
    Returns list of track URIs (deduplicated).
    """
    # Get all tracks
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

    # Pick by position (1-indexed)
    for pos in positions:
        idx = pos - 1
        if 0 <= idx < len(all_tracks):
            track = all_tracks[idx]
            if track["id"] not in picked_ids:
                picked_uris.append(track["uri"])
                picked_ids.add(track["id"])

    # Find most popular track using full track details (which include popularity)
    track_ids = [t["id"] for t in all_tracks if t["id"]]
    if track_ids:
        # Spotify API limits to 50 tracks per call
        full_tracks = []
        for i in range(0, len(track_ids), 50):
            batch = track_ids[i:i+50]
            full_tracks.extend(sp.tracks(batch)["tracks"])

        # Sort by popularity descending
        most_popular = max(full_tracks, key=lambda t: t.get("popularity", 0) if t else 0)
        if most_popular and most_popular["id"] not in picked_ids:
            picked_uris.append(most_popular["uri"])
            picked_ids.add(most_popular["id"])

    return picked_uris


def create_playlist(sp, user_id, name, description=""):
    """Create a new playlist and return its ID."""
    playlist = sp.user_playlist_create(
        user_id,
        name,
        public=True,
        description=description,
    )
    return playlist["id"]


def add_tracks_to_playlist(sp, playlist_id, track_uris):
    """Add tracks to a playlist in batches of 100."""
    for i in range(0, len(track_uris), 100):
        batch = track_uris[i:i+100]
        sp.playlist_add_items(playlist_id, batch)


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    sp, user_id = get_spotify_client()

    results_summary = []

    for section_name, albums in SECTIONS:
        playlist_name = f"{PLAYLIST_DATE} {section_name}"
        print(f"\n{'='*60}")
        print(f"📀 Creating playlist: {playlist_name}")
        print(f"{'='*60}")

        description = f"NPR New Music Friday {section_name} — {PLAYLIST_DATE}. Tracks 1, 4, 7 + most popular from each album."
        playlist_id = create_playlist(sp, user_id, playlist_name, description)
        print(f"   ✅ Playlist created: {playlist_name}")

        all_track_uris = []
        found = 0
        missed = []

        for entry in albums:
            artist = entry["artist"]
            album_name = entry["album"]
            print(f"\n   🔍 Searching: {artist} — {album_name}...", end=" ")

            album_id = search_album(sp, artist, album_name)
            if not album_id:
                print("❌ NOT FOUND")
                missed.append(f"{artist} — {album_name}")
                continue

            track_uris = get_track_picks(sp, album_id)
            if track_uris:
                all_track_uris.extend(track_uris)
                print(f"✅ {len(track_uris)} tracks")
                found += 1
            else:
                print("⚠️  No tracks available")
                missed.append(f"{artist} — {album_name}")

        # Add all tracks to the playlist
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

        print(f"\n   📊 {found}/{len(albums)} albums found, {len(all_track_uris)} tracks added")
        if missed:
            print(f"   ⚠️  Missed: {', '.join(missed)}")

    # Final summary
    print(f"\n\n{'='*60}")
    print("🎉 DONE! Summary:")
    print(f"{'='*60}")
    for s in results_summary:
        print(f"\n   🎵 {s['playlist']}")
        print(f"      Albums: {s['albums_found']}/{s['albums_found'] + s['albums_missed']}  |  Tracks: {s['total_tracks']}")
        if s["missed"]:
            print(f"      Missed: {', '.join(s['missed'])}")

    # Save summary to JSON for the scan app
    summary_path = os.path.join(os.path.dirname(__file__), "playlist_data.json")
    with open(summary_path, "w") as f:
        json.dump({
            "date": PLAYLIST_DATE,
            "playlists": [
                {"name": s["playlist"], "id": s["playlist_id"], "tracks": s["total_tracks"]}
                for s in results_summary
            ],
        }, f, indent=2)
    print(f"\n   📁 Playlist data saved to {summary_path}")
    print(f"\n   💡 Note: Spotify API can't create folders.")
    print(f"      Manually drag these playlists into your 'NPR New Music Friday' folder.")


if __name__ == "__main__":
    main()
