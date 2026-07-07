"""
Thin wrappers around ffmpeg/ffprobe. We use the CLI tools directly (via
subprocess) rather than a Python video library: ffmpeg's filter syntax
(zoompan, xfade, concat) has been stable for years, which matters more for a
long-lived pipeline than a slightly more Pythonic API that has changed its
method names across major versions.

Requires the `ffmpeg` binary on PATH (includes ffprobe). On most systems:
  macOS:   brew install ffmpeg
  Ubuntu:  sudo apt install ffmpeg
  Windows: https://ffmpeg.org/download.html (add to PATH)
"""
import json
import subprocess


def get_duration_seconds(media_path):
    """Duration of an audio or video file, via ffprobe."""
    result = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "json", media_path,
        ],
        capture_output=True, text=True, check=True,
    )
    data = json.loads(result.stdout)
    return float(data["format"]["duration"])


def run_ffmpeg(args, description=""):
    """Run ffmpeg with -y (overwrite). Raises with the real stderr on failure
    instead of a bare non-zero exit code, since ffmpeg's error is almost
    always the useful part."""
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"] + args
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed ({description}):\n{result.stderr[-2000:]}")
    return result


def check_ffmpeg_available():
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False
