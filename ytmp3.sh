#!/usr/bin/env bash
set -euo pipefail

OUT_DIR="${MUSIC_DIR:-$HOME/Music/yt-dlp}"

for cmd in yt-dlp ffmpeg; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Error: '$cmd' is not installed or not in PATH." >&2
    exit 1
  fi
done

URL="${1:-}"
if [[ -z "$URL" ]]; then
  read -r -p "Enter YouTube video or playlist URL: " URL
fi

if [[ -z "$URL" ]]; then
  echo "Error: No URL provided." >&2
  exit 1
fi

mkdir -p "$OUT_DIR"

CROP_EXPR="crop='min(iw\,ih)':'min(iw\,ih)'"

yt-dlp \
  -f "ba/b" \
  --extract-audio \
  --audio-format mp3 \
  --audio-quality 0 \
  --embed-metadata \
  --embed-thumbnail \
  --convert-thumbnails jpg \
  --ppa "ThumbnailsConvertor:-qmin 1 -q:v 1 -vf ${CROP_EXPR}" \
  -P "$OUT_DIR" \
  -o "%(playlist_title|)s%(playlist_title&/|,)s%(playlist_index&{:02d} - |)s%(title)s.%(ext)s" \
  "$URL"