#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <input.mkv> [output_prefix]" >&2
  exit 1
fi

input="$1"
if [[ ! -f "$input" ]]; then
  echo "Error: File not found: $input" >&2
  exit 1
fi

for cmd in ffprobe ffmpeg; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Error: '$cmd' is required but not installed." >&2
    exit 1
  fi
done

# Find the first subtitle stream marked with disposition default=1
# Output format: <stream_index>|<codec_name>
track_info="$(
  ffprobe -v error \
    -select_streams s \
    -show_entries stream=index,codec_name:stream_disposition=default \
    -of csv=p=0 "$input" |
    awk -F',' '
      {
        idx = $1
        codec = $2
        def = $3
        if (def == 1) {
          print idx "|" codec
          exit 0
        }
      }
    '
)"

if [[ -z "$track_info" ]]; then
  echo "No default subtitle track found in '$input'." >&2
  exit 1
fi

stream_idx="${track_info%%|*}"
codec_name="${track_info##*|}"

base_name="${2:-${input%.*}}"

case "$codec_name" in
  subrip|srt)
    out_file="${base_name}.ass"
    echo "Found default SRT subtitle (stream #$stream_idx). Converting to '$out_file'..."
    ffmpeg -v error -y -i "$input" -map "0:${stream_idx}" -c:s ass "$out_file"
    ;;
  ass|ssa)
    out_file="${base_name}.ass"
    echo "Found default ASS subtitle (stream #$stream_idx). Saving to '$out_file'..."
    ffmpeg -v error -y -i "$input" -map "0:${stream_idx}" -c:s copy "$out_file"
    ;;
  webvtt|vtt)
    out_file="${base_name}.vtt"
    echo "Found default WebVTT subtitle (stream #$stream_idx). Saving to '$out_file'..."
    ffmpeg -v error -y -i "$input" -map "0:${stream_idx}" -c:s copy "$out_file"
    ;;
  hdmv_pgs_subtitle|pgs)
    out_file="${base_name}.sup"
    echo "Found default PGS bitmap subtitle (stream #$stream_idx). Saving to '$out_file'..."
    ffmpeg -v error -y -i "$input" -map "0:${stream_idx}" -c:s copy "$out_file"
    ;;
  dvd_subtitle|vobsub)
    out_file="${base_name}.idx"
    echo "Found default VobSub subtitle (stream #$stream_idx). Saving to '$out_file'..."
    ffmpeg -v error -y -i "$input" -map "0:${stream_idx}" -c:s copy "$out_file"
    ;;
  *)
    out_file="${base_name}.${codec_name}"
    echo "Found default subtitle codec '$codec_name' (stream #$stream_idx). Saving to '$out_file'..."
    ffmpeg -v error -y -i "$input" -map "0:${stream_idx}" -c:s copy "$out_file"
    ;;
esac

echo "Done: $out_file"
