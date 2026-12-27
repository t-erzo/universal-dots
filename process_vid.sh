#!/bin/bash
set -u

if [ -z "$1" ]; then
    echo "Usage: $0 <input_video>"
    exit 1
fi

INPUT="$1"
SUBS="${INPUT%.*}.ass"

if [ ! -f "$INPUT" ]; then
    echo "Error: Video file '$INPUT' not found."
    exit 1
fi

FILENAME="${INPUT##*/}"
NAME="${FILENAME%.*}"
OUTPUT="${NAME}-480x320-burned.mpg"

FONT_DIR="$(mktemp -d)"
cleanup() {
    rm -rf -- "$FONT_DIR"
}
trap cleanup EXIT

# Extract attached fonts (e.g., .ttf/.otf) from MKV into FONT_DIR.
# Use || true in case the input file has no attachments.
(
    cd "$FONT_DIR" || exit 1
    ffmpeg -nostdin -loglevel error -dump_attachment:t "" -i "$INPUT" || true
)

# Escape single quotes in paths for the ffmpeg filtergraph
ESCAPED_SUBS="${SUBS//\'/\'\\\'\'}"
ESCAPED_FONT_DIR="${FONT_DIR//\'/\'\\\'\'}"

echo "Processing '$INPUT' -> '$OUTPUT' (MPEG-2 480x320 @ ~800k)..."

ffmpeg -nostdin -loglevel error -stats \
       -vaapi_device /dev/dri/renderD128 \
       -hwaccel vaapi -hwaccel_output_format vaapi \
       -i "$INPUT" \
       -vf "scale_vaapi=w=-2:h=320,hwdownload,format=nv12,subtitles='${ESCAPED_SUBS}':fontsdir='${ESCAPED_FONT_DIR}',scale=480:320:force_original_aspect_ratio=decrease,pad=480:320:(ow-iw)/2:(oh-ih)/2,fps=30000/1001" \
       -c:v mpeg2video \
       -b:v 800k \
       -maxrate 1500k \
       -bufsize 1000k \
       -c:a mp2 \
       -b:a 128k \
       -ar 44100 \
       -ac 2 \
       "$OUTPUT"

if [ $? -eq 0 ]; then
    echo "Done! Output saved to: $OUTPUT"
    ls -lh "$OUTPUT"
else
    echo "Error: FFmpeg conversion failed!" >&2
    exit 1
fi