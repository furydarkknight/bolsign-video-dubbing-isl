import shutil
import subprocess
from pathlib import Path
from typing import Optional


class MediaError(RuntimeError):
    """Raised when media probing or processing fails."""


def probe_video_duration(video_path: Path, required: bool = False) -> Optional[float]:
    """Return media duration in seconds using ffprobe.

    If ffprobe is unavailable:
      - raises MediaError when required=True (live mode)
      - returns None when required=False (MOCK_MODE fallback)
    """
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        if required:
            raise MediaError("ffprobe is not available on the server to verify video duration.")
        return None

    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if result.returncode != 0:
        err = (result.stderr or "").strip()
        raise MediaError(f"Could not read video metadata: {err or 'invalid media file'}")

    raw = (result.stdout or "").strip()
    try:
        duration = float(raw)
    except ValueError as exc:
        raise MediaError("Could not determine video duration from uploaded file.") from exc

    if duration <= 0:
        raise MediaError("Uploaded video has zero or invalid duration.")
    return duration
