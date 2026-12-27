#!/usr/bin/env python3
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def get_subtitle_streams(mkv_path: Path) -> list[dict]:
    cmd = [
        "ffprobe",
        "-v", "quiet",
        "-print_format", "json",
        "-show_streams",
        "-select_streams", "s",
        str(mkv_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)
    return data.get("streams", [])


def main() -> None:
    if len(sys.argv) != 2:
        print(f"Usage: {Path(sys.argv[0]).name} <file.mkv>")
        sys.exit(1)

    input_path = Path(sys.argv[1]).resolve()
    if not input_path.is_file():
        print(f"Error: File not found: {input_path}")
        sys.exit(1)

    subs = get_subtitle_streams(input_path)
    if not subs:
        print("No subtitle tracks found in this file.")
        sys.exit(0)

    print(f"\nSubtitle tracks in '{input_path.name}':")
    for idx, stream in enumerate(subs):
        tags = stream.get("tags", {})
        lang = tags.get("language", "und")
        title = tags.get("title", "")
        codec = stream.get("codec_name", "unknown")
        is_default = bool(stream.get("disposition", {}).get("default", 0))
        default_label = " [DEFAULT]" if is_default else ""
        title_label = f" - \"{title}\"" if title else ""
        print(f"  {idx}: ({lang}) {codec}{title_label}{default_label}")

    print("  n: None (turn off default flag on all subtitle tracks)")
    choice = input("\nSelect default subtitle track: ").strip().lower()

    if choice == "n":
        selected_idx = None
    elif choice.isdigit() and 0 <= int(choice) < len(subs):
        selected_idx = int(choice)
    else:
        print("Invalid selection.")
        sys.exit(1)

    # Create temp file in the same directory so os.replace() stays on the same filesystem
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{input_path.stem}.",
        suffix=".tmp.mkv",
        dir=str(input_path.parent),
    )
    os.close(fd)
    temp_path = Path(temp_name)

    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel", "error",
        "-y",
        "-i", str(input_path),
        "-map", "0",
        "-c", "copy",
    ]

    for idx in range(len(subs)):
        cmd.extend([f"-disposition:s:{idx}", "0"])

    if selected_idx is not None:
        cmd.extend([f"-disposition:s:{selected_idx}", "default"])

    cmd.append(str(temp_path))

    try:
        print(f"Remuxing '{input_path.name}'...")
        subprocess.run(cmd, check=True)
        os.replace(temp_path, input_path)
        print(f"Updated '{input_path.name}' in place.")
    except subprocess.CalledProcessError:
        if temp_path.exists():
            temp_path.unlink()
        print("Error: ffmpeg failed. Original file was left untouched.")
        sys.exit(1)
    except Exception:
        if temp_path.exists():
            temp_path.unlink()
        raise


if __name__ == "__main__":
    main()