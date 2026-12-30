import shutil
import subprocess
from pathlib import Path
from typing import List, Optional, Tuple


class MediaError(RuntimeError):
    """Raised when media probing or processing fails."""


def _require_ffmpeg() -> str:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise MediaError("ffmpeg is not available on the server.")
    return ffmpeg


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


def extract_audio_wav(video_path: Path, out_wav_path: Path) -> Path:
    """Extract mono 16 kHz PCM WAV audio suitable for Sarvam STT."""
    ffmpeg = _require_ffmpeg()
    out_wav_path.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(video_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(out_wav_path),
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if result.returncode != 0 or not out_wav_path.exists():
        raise MediaError(f"FFmpeg audio extraction failed: {(result.stderr or '').strip()}")
    return out_wav_path


def split_audio_chunks(
    wav_path: Path, chunks_dir: Path, max_chunk_seconds: float = 28.0
) -> List[Tuple[Path, float]]:
    """Split WAV audio into chunks <= max_chunk_seconds (fits Sarvam 30s REST limit).

    Returns list of (chunk_path, start_offset_seconds).
    """
    ffmpeg = _require_ffmpeg()
    chunks_dir.mkdir(parents=True, exist_ok=True)
    pattern = chunks_dir / "chunk_%03d.wav"
    result = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(wav_path),
            "-f",
            "segment",
            "-segment_time",
            str(max_chunk_seconds),
            "-reset_timestamps",
            "1",
            "-c",
            "copy",
            str(pattern),
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if result.returncode != 0:
        raise MediaError(f"FFmpeg audio splitting failed: {(result.stderr or '').strip()}")

    chunk_files = sorted(chunks_dir.glob("chunk_*.wav"))
    if not chunk_files:
        raise MediaError("FFmpeg produced no audio chunks.")

    chunks_with_offsets: List[Tuple[Path, float]] = []
    offset = 0.0
    for cpath in chunk_files:
        chunks_with_offsets.append((cpath, round(offset, 3)))
        dur = probe_video_duration(cpath, required=False)
        offset += dur if dur is not None else max_chunk_seconds
    return chunks_with_offsets


def _build_atempo_chain(speed_ratio: float) -> str:
    """Build valid FFmpeg atempo filter chain (each stage in [0.5, 2.0])."""
    clamped = max(0.75, min(1.5, speed_ratio))
    if abs(clamped - 1.0) < 0.03:
        return "anull"
    return f"atempo={clamped:.4f}"


def fit_audio_to_duration(in_wav: Path, out_wav: Path, target_duration: float) -> Path:
    """Time-fit synthesized speech WAV to target_duration using atempo + pad/trim."""
    ffmpeg = _require_ffmpeg()
    target = max(0.2, float(target_duration))
    actual = probe_video_duration(in_wav, required=False) or target
    ratio = actual / target if target > 0 else 1.0
    atempo = _build_atempo_chain(ratio)
    filter_expr = f"{atempo},apad=whole_dur={target:.3f}"

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(in_wav),
            "-af",
            filter_expr,
            "-t",
            f"{target:.3f}",
            "-ac",
            "1",
            "-ar",
            "22050",
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if result.returncode != 0 or not out_wav.exists():
        raise MediaError(f"FFmpeg audio timing fit failed: {(result.stderr or '').strip()}")
    return out_wav


def merge_segment_audios(
    segment_wavs: List[Tuple[Path, float]],
    total_duration: float,
    out_wav_path: Path,
) -> Path:
    """Overlay fitted segment WAVs at their start timestamps onto a single WAV."""
    ffmpeg = _require_ffmpeg()
    if not segment_wavs:
        raise MediaError("No synthesized audio segments to merge.")

    duration = max(total_duration, 0.5)
    out_wav_path.parent.mkdir(parents=True, exist_ok=True)

    inputs: List[str] = ["-f", "lavfi", "-t", f"{duration:.3f}", "-i", "anullsrc=r=22050:cl=mono"]
    filter_parts: List[str] = ["[0:a]anull[base]"]
    mix_labels: List[str] = ["[base]"]

    for idx, (wav_path, start_sec) in enumerate(segment_wavs, start=1):
        inputs.extend(["-i", str(wav_path)])
        delay_ms = max(0, int(round(start_sec * 1000)))
        label = f"[s{idx}]"
        filter_parts.append(f"[{idx}:a]adelay={delay_ms}|{delay_ms}{label}")
        mix_labels.append(label)

    filter_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0[out]"
    )
    filter_complex = ";".join(filter_parts)

    result = subprocess.run(
        [
            ffmpeg,
            "-y",
            *inputs,
            "-filter_complex",
            filter_complex,
            "-map",
            "[out]",
            "-ac",
            "1",
            "-ar",
            "22050",
            "-c:a",
            "pcm_s16le",
            str(out_wav_path),
        ],
        capture_output=True,
        text=True,
        timeout=90,
        check=False,
    )
    if result.returncode != 0 or not out_wav_path.exists():
        raise MediaError(f"FFmpeg audio merge failed: {(result.stderr or '').strip()}")
    return out_wav_path


def mux_audio_into_video(
    original_video_path: Path, dubbed_wav_path: Path, out_mp4_path: Path
) -> Path:
    """Replace the video's audio track with the merged dubbed WAV, keeping video stream."""
    ffmpeg = _require_ffmpeg()
    out_mp4_path.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(original_video_path),
            "-i",
            str(dubbed_wav_path),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-shortest",
            str(out_mp4_path),
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if result.returncode != 0 or not out_mp4_path.exists():
        raise MediaError(f"FFmpeg video mux failed: {(result.stderr or '').strip()}")
    return out_mp4_path
