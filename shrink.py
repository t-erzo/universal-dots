#!/usr/bin/env python3
import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert an image to a target size in MB using ImageMagick (magick)."
    )
    parser.add_argument("input_file", type=Path, help="Path to the input image")
    parser.add_argument("target_mb", type=int, help="Target file size in MB (integer)")
    parser.add_argument(
        "-f",
        "--format",
        dest="fmt",
        default="webp",
        help="Output format/extension (default: webp)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Output file path (default: <input_stem>.<format>)",
    )
    parser.add_argument(
        "--resize-fallback",
        action="store_true",
        help="Scale image down if quality=1 still exceeds target size",
    )
    return parser.parse_args()


def encode_image(
    src: Path, dst: Path, quality: int, scale_pct: int | None = None
) -> int:
    cmd = ["magick", str(src)]
    if scale_pct is not None:
        cmd.extend(["-resize", f"{scale_pct}%"])
    # webp:lossless=false ensures lossy quality adjustments take effect for WebP
    if dst.suffix.lower() == ".webp":
        cmd.extend(["-define", "webp:lossless=false"])
    cmd.extend(["-quality", str(quality), str(dst)])
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return dst.stat().st_size


def find_best_quality(src: Path, out_path: Path, target_bytes: int, scale_pct: int | None = None) -> tuple[int, int, Path]:
    low, high = 1, 100
    best_quality = 1
    best_size: int | None = None

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_file = Path(tmpdir) / f"candidate{out_path.suffix}"
        best_tmp = Path(tmpdir) / f"best{out_path.suffix}"

        while low <= high:
            mid = (low + high) // 2
            size = encode_image(src, tmp_file, mid, scale_pct=scale_pct)

            if size <= target_bytes:
                best_quality = mid
                best_size = size
                shutil.copy2(tmp_file, best_tmp)
                low = mid + 1  # Try higher quality within budget
            else:
                high = mid - 1  # Need smaller file

        if best_size is not None:
            shutil.copy2(best_tmp, out_path)
            return best_quality, best_size, out_path

        # Even quality=1 was larger than target_bytes; write lowest-quality attempt
        size = encode_image(src, tmp_file, 1, scale_pct=scale_pct)
        shutil.copy2(tmp_file, out_path)
        return 1, size, out_path


def main() -> None:
    args = parse_args()

    if not shutil.which("magick"):
        raise SystemExit("Error: 'magick' not found. Install it with: sudo pacman -S imagemagick")

    if not args.input_file.is_file():
        raise SystemExit(f"Error: Input file not found: {args.input_file}")

    if args.target_mb <= 0:
        raise SystemExit("Error: target_mb must be a positive integer.")

    fmt = args.fmt.lstrip(".").lower()
    out_path = args.output if args.output else args.input_file.with_suffix(f".{fmt}")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Using binary MB (MiB: 1024 * 1024). Change to 1_000_000 if you prefer decimal MB.
    target_bytes = args.target_mb * 1024 * 1024

    quality, actual_bytes, final_path = find_best_quality(
        args.input_file, out_path, target_bytes
    )

    if actual_bytes > target_bytes and args.resize_fallback:
        for pct in (80, 65, 50, 35, 25):
            quality, actual_bytes, final_path = find_best_quality(
                args.input_file, out_path, target_bytes, scale_pct=pct
            )
            if actual_bytes <= target_bytes:
                break

    actual_mb = actual_bytes / (1024 * 1024)
    print(f"Saved: {final_path}")
    print(f"Size:  {actual_mb:.2f} MiB ({actual_bytes:,} bytes) | Target: {args.target_mb} MiB | Quality: {quality}")


if __name__ == "__main__":
    main()
