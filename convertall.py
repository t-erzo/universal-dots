#!/usr/bin/env python3
import os
import sys
import subprocess
from pathlib import Path

try:
    from tqdm import tqdm
except ImportError:
    print("Error: The 'tqdm' module is required for the progress bar.")
    print("Install it via: pip install tqdm")
    sys.exit(1)

import concurrent.futures

# Configuration
CONCURRENT_JOBS = 4            # Run 4 files simultaneously
TARGET_DIR = Path(".")         # Directory containing your videos
OUTPUT_DIR = Path("converted") # Separate folder for finished videos
VIDEO_EXTENSIONS = (".mkv", ".mp4", ".mpg", ".mpeg", ".avi", ".webm")

def escape_ffmpeg_path(path: Path) -> str:
    """Escapes special characters for FFmpeg filter paths (colons, brackets, etc.)."""
    # Convert to absolute path string and escape characters special to FFmpeg filters
    path_str = str(path.resolve())
    for char in ['\\', ':', ',', '[', ']', "'"]:
        path_str = path_str.replace(char, f'\\{char}')
    return path_str

def extract_subtitle(video_path: Path) -> Path | None:
    """Automatically detects and extracts the default subtitle stream to an ASS/subtitle file."""
    base_name = video_path.with_suffix("")
    ass_file = base_name.with_suffix(".ass")
    
    ffprobe_cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "s",
        "-show_entries", "stream=index,codec_name:stream_disposition=default",
        "-of", "csv=p=0", str(video_path)
    ]
    
    try:
        res = subprocess.run(ffprobe_cmd, capture_output=True, text=True, check=True)
        lines = res.stdout.strip().splitlines()
        
        stream_idx = None
        codec_name = None
        for line in lines:
            parts = line.split(",")
            if len(parts) >= 3 and parts[2] == "1":  # default=1
                stream_idx = parts[0]
                codec_name = parts[1]
                break
        
        if not stream_idx and lines:
            parts = lines[0].split(",")
            stream_idx = parts[0]
            codec_name = parts[1]
            
        if not stream_idx:
            return None
            
        if codec_name in ["subrip", "srt"]:
            cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(video_path), "-map", f"0:{stream_idx}", "-c:s", "ass", str(ass_file)]
        else:
            ext_map = {"ass": "ass", "ssa": "ass", "webvtt": "vtt", "hdmv_pgs_subtitle": "sup", "dvd_subtitle": "idx"}
            target_ext = ext_map.get(codec_name, codec_name)
            ass_file = base_name.with_suffix(f".{target_ext}")
            cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(video_path), "-map", f"0:{stream_idx}", "-c:s", "copy", str(ass_file)]
            
        subprocess.run(cmd, check=True)
        return ass_file if ass_file.exists() else None
    except Exception:
        return None

def process_video(video_path: Path):
    """Processes subtitle extraction and executes optimized pure-CPU high-fidelity encoding."""
    OUTPUT_DIR.mkdir(exist_ok=True)
    output_path = OUTPUT_DIR / f"{video_path.stem}-480x320-burned.mpg"
    
    # 1. Extract subtitles
    sub_file = extract_subtitle(video_path)
    
    # 2. Pure CPU FFmpeg command
    ffmpeg_cmd = [
        "ffmpeg", "-nostdin", "-loglevel", "error", "-stats",
        "-i", str(video_path)
    ]
    
    # 3. Filter graph with properly escaped subtitle paths
    if sub_file and sub_file.exists():
        escaped_sub = escape_ffmpeg_path(sub_file)
        vf_str = (
            f"subtitles='{escaped_sub}':force_style='FontName=Arial',"
            f"scale=480:320:force_original_aspect_ratio=decrease:flags=lanczos,"
            f"pad=480:320:(ow-iw)/2:(oh-ih)/2"
        )
    else:
        vf_str = (
            f"scale=480:320:force_original_aspect_ratio=decrease:flags=lanczos,"
            f"pad=480:320:(ow-iw)/2:(oh-ih)/2"
        )

    ffmpeg_cmd.extend(["-vf", vf_str])
    
    # 4. High-Fidelity Encoder Parameters (MPEG-2, 1500k bitrate, multi-threaded CPU)
    ffmpeg_cmd.extend([
        "-c:v", "mpeg2video",
        "-threads", "6",
        "-b:v", "1500k",
        "-maxrate", "2500k",
        "-bufsize", "1500k",
        "-qmin", "2",
        "-qmax", "8",
        "-mbd", "rd",
        "-trellis", "2",
        "-c:a", "mp2",
        "-b:a", "192k",
        "-ar", "44100",
        "-ac", "2",
        str(output_path),
        "-y"
    ])
    
    try:
        subprocess.run(ffmpeg_cmd, check=True, capture_output=True)
    except subprocess.CalledProcessError as e:
        print(f"\nError converting {video_path.name}: {e.stderr.decode()}", file=sys.stderr)
    finally:
        # Cleanup temporary subtitle file from source directory
        if sub_file and sub_file.exists():
            try:
                sub_file.unlink()
            except Exception:
                pass

def main():
    videos = [p for p in TARGET_DIR.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS]
    
    if not videos:
        print(f"No video files found in '{TARGET_DIR.absolute()}'")
        return
        
    print(f"Found {len(videos)} video files. Processing 4 files concurrently on CPU...")
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=CONCURRENT_JOBS) as executor:
        list(tqdm(executor.map(process_video, videos), total=len(videos), desc="Batch Converting"))

    print(f"\nAll conversions complete! Output files saved to: {OUTPUT_DIR.absolute()}/")

if __name__ == "__main__":
    main()