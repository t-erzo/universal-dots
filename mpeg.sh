#!/usr/bin/env bash
set -euo pipefail

ROTATE=0
INPUT=""
OUTPUT=""

usage() {
  echo "Usage: $0 -i <input_file> [-o <output_file>] [-r]"
  echo "  -i  Input video file (required)"
  echo "  -o  Output MPEG-2 file (default: <input_basename>.mpg)"
  echo "  -r  Rotate 90 degrees clockwise in software"
  exit 1
}

while getopts ":i:o:rh" opt; do
  case "$opt" in
    i) INPUT="$OPTARG" ;;
    o) OUTPUT="$OPTARG" ;;
    r) ROTATE=1 ;;
    h|*) usage ;;
  esac
done

if [[ -z "$INPUT" ]]; then
  echo "Error: Input file (-i) is required." >&2
  usage
fi

if [[ ! -f "$INPUT" ]]; then
  echo "Error: Input file not found: $INPUT" >&2
  exit 1
fi

if [[ -z "$OUTPUT" ]]; then
  BASE_NAME="${INPUT%.*}"
  OUTPUT="${BASE_NAME}.mpg"
fi

# Build software filter chain after VAAPI decode + download
VF_CHAIN="scale_vaapi=w=-2:h=320,hwdownload,format=nv12"

if [[ "$ROTATE" -eq 1 ]]; then
  VF_CHAIN="${VF_CHAIN},transpose=1"
fi

VF_CHAIN="${VF_CHAIN},scale=480:320:force_original_aspect_ratio=decrease,pad=480:320:(ow-iw)/2:(oh-ih)/2,fps=30000/1001"

ffmpeg -nostdin -loglevel error -stats \
  -vaapi_device /dev/dri/renderD128 \
  -hwaccel vaapi -hwaccel_output_format vaapi \
  -i "$INPUT" \
  -vf "$VF_CHAIN" \
  -c:v mpeg2video \
  -b:v 800k \
  -maxrate 1500k \
  -bufsize 1000k \
  -c:a mp2 \
  -b:a 128k \
  -ar 44100 \
  -ac 2 \
  "$OUTPUT"
