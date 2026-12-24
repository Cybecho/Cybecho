"""Spotify 플레이리스트에서 곡을 가져와 README 음악 그리드(4x4)를 갱신한다.

API 키 없이 임베드 페이지의 __NEXT_DATA__ JSON을 파싱한다.
커버 이미지를 못 찾은 곡은 oEmbed 썸네일로 보완한다.
"""

import json
import random
import re
import urllib.parse
import urllib.request
from pathlib import Path

PLAYLIST_URL = "https://open.spotify.com/playlist/37i9dQZF1EpkdElHcZTkss"
GRID_SIZE = 16
COLUMNS = 4
ROOT = Path(__file__).resolve().parent
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; profile-readme/1.0)"}


def fetch(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8", "replace")


def image_urls(node):
    if isinstance(node, str):
        return [node] if "i.scdn.co/image/" in node else []
    if isinstance(node, dict):
        urls = []
        for value in node.values():
            urls.extend(image_urls(value))
        return urls
    if isinstance(node, list):
        urls = []
        for item in node:
            urls.extend(image_urls(item))
        return urls
    return []


def collect_tracks(node, tracks):
    if isinstance(node, dict):
        uri = node.get("uri", "")
        if isinstance(uri, str) and uri.startswith("spotify:track:"):
            track_id = uri.rsplit(":", 1)[-1]
            covers = image_urls(node)
            if track_id not in tracks or (covers and not tracks[track_id]):
                tracks[track_id] = covers[0] if covers else tracks.get(track_id)
        for value in node.values():
            collect_tracks(value, tracks)
    elif isinstance(node, list):
        for item in node:
            collect_tracks(item, tracks)


def cover_from_oembed(track_id):
    track_url = f"https://open.spotify.com/track/{track_id}"
    oembed_url = "https://open.spotify.com/oembed?url=" + urllib.parse.quote(track_url, safe="")
    try:
        return json.loads(fetch(oembed_url)).get("thumbnail_url")
    except Exception:
        return None


def load_tracks():
    embed_url = PLAYLIST_URL.replace("open.spotify.com/playlist/", "open.spotify.com/embed/playlist/")
    html = fetch(embed_url)
    tracks = {}
    match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if match:
        collect_tracks(json.loads(match.group(1)), tracks)
    for track_id in re.findall(r"spotify:track:([A-Za-z0-9]+)", html):
        tracks.setdefault(track_id, None)
    result = []
    for track_id, cover in tracks.items():
        cover = cover or cover_from_oembed(track_id)
        if cover:
            result.append((track_id, cover))
    return result


def main():
    tracks = load_tracks()
    if len(tracks) < GRID_SIZE:
        raise SystemExit(f"플레이리스트에서 커버 있는 곡을 {len(tracks)}개만 찾았습니다.")
    selected = random.sample(tracks, GRID_SIZE)
    rows = []
    for start in range(0, GRID_SIZE, COLUMNS):
        cells = "".join(
            f'<td><a href="https://open.spotify.com/track/{track_id}">'
            f'<img src="{cover}" width="160" height="160" alt=""></a></td>'
            for track_id, cover in selected[start:start + COLUMNS]
        )
        rows.append(f"<tr>{cells}</tr>")
    table = "<table>" + "".join(rows) + "</table>"
    (ROOT / "table.html").write_text(table + "\n", encoding="utf-8")
    origin = (ROOT / "README_origin.md").read_text(encoding="utf-8")
    (ROOT / "README.md").write_text(origin.rstrip("\n") + "\n<br/> " + table + "\n", encoding="utf-8")
    print(f"{GRID_SIZE} tracks written to README.md")


if __name__ == "__main__":
    main()
