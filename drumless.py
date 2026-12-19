"""Drumless - remove the drum track from a song.

Uses Demucs (Meta's music source separation model) to estimate the drum stem,
then subtracts it from the original mix. Decoding/encoding goes through a
bundled ffmpeg binary, so most audio formats work for both input and output.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

AUDIO_EXTS = {
    ".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".wma",
    ".aif", ".aiff", ".alac", ".mp4", ".webm", ".mkv", ".mka",
}

# Encoder settings per output extension. Anything else: let ffmpeg decide.
ENCODERS = {
    ".mp3": ["-c:a", "libmp3lame", "-b:a", "320k"],
    ".wav": ["-c:a", "pcm_s16le"],
    ".flac": ["-c:a", "flac"],
    ".m4a": ["-c:a", "aac", "-b:a", "256k"],
    ".aac": ["-c:a", "aac", "-b:a", "256k"],
    ".mp4": ["-c:a", "aac", "-b:a", "256k"],
    ".ogg": ["-c:a", "libvorbis", "-q:a", "6"],
    ".oga": ["-c:a", "libvorbis", "-q:a", "6"],
    ".opus": ["-c:a", "libopus", "-b:a", "192k"],
    ".aif": ["-c:a", "pcm_s16be"],
    ".aiff": ["-c:a", "pcm_s16be"],
}
# Output formats that can hold embedded cover art.
COVER_ART_EXTS = {".mp3", ".m4a", ".flac"}
# Containers whose input we can read but should not write back as-is.
OUTPUT_FALLBACK = {".wma": ".mp3", ".alac": ".m4a", ".webm": ".opus", ".mkv": ".flac", ".mka": ".flac"}


def ffmpeg_exe() -> str:
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def probe(path: Path) -> tuple[int, int]:
    """Return (sample_rate, channels) of the first audio stream."""
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(path)],
                       capture_output=True, text=True, errors="replace")
    m = re.search(r"Audio: .*?(\d+) Hz, ([^,]+)", r.stderr)
    if not m:
        raise RuntimeError(f"No audio stream found in {path}")
    layout = m.group(2).strip()
    if layout == "mono":
        ch = 1
    elif layout == "stereo":
        ch = 2
    else:
        n = re.match(r"(\d+)", layout)
        ch = int(n.group(1)) if n else 2
    return int(m.group(1)), ch


def decode(path: Path, sr: int) -> np.ndarray:
    """Decode any audio file to float32 stereo at `sr`, shape (2, n)."""
    cmd = [ffmpeg_exe(), "-v", "error", "-i", str(path), "-map", "0:a:0",
           "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode(errors="replace"))
    return np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).T.copy()


def encode(wav: np.ndarray, sr: int, out: Path, src: Path, out_sr: int, out_ch: int) -> None:
    """Encode (2, n) float32 audio to `out`, copying tags from `src`."""
    cmd = [ffmpeg_exe(), "-v", "error", "-y",
           "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "-",
           "-i", str(src), "-map", "0:a", "-map_metadata", "1"]
    if out.suffix.lower() in COVER_ART_EXTS:
        # Carry over embedded cover art, if the source has any ("?" = optional).
        cmd += ["-map", "1:v?", "-c:v", "copy", "-disposition:v", "attached_pic"]
    cmd += ["-ar", str(out_sr), "-ac", str(min(out_ch, 2))]
    cmd += ENCODERS.get(out.suffix.lower(), [])
    if out.suffix.lower() == ".mp3":
        cmd += ["-id3v2_version", "3"]
    cmd.append(str(out))
    data = np.ascontiguousarray(wav.T, dtype=np.float32).tobytes()
    r = subprocess.run(cmd, input=data, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode(errors="replace"))


def load_model(name: str):
    from demucs.apply import BagOfModels
    from demucs.pretrained import get_model

    model = get_model(name)
    if isinstance(model, BagOfModels):
        # Fine-tuned bags (e.g. htdemucs_ft) hold one specialist per stem.
        # Only the drums specialist matters here, so skip the others (~4x faster).
        i = model.sources.index("drums")
        used = [m for m, w in zip(model.models, model.weights) if w[i] != 0]
        if len(used) == 1:
            model = used[0]
    model.eval()
    return model


def separate_drums(model, wav: np.ndarray, device: str, shifts: int, overlap: float) -> np.ndarray:
    import torch
    from demucs.apply import apply_model

    x = torch.from_numpy(wav)
    ref = x.mean(0)
    mean, std = ref.mean(), ref.std() + 1e-8
    x = (x - mean) / std
    with torch.no_grad():
        sources = apply_model(model, x[None], device=device, shifts=shifts,
                              split=True, overlap=overlap, progress=True)[0]
    drums = sources[model.sources.index("drums")] * std + mean
    return drums.cpu().numpy()


def output_path(src: Path, out_dir: Path | None, fmt: str | None, suffix: str) -> Path:
    ext = ("." + fmt.lstrip(".")) if fmt else src.suffix.lower()
    ext = OUTPUT_FALLBACK.get(ext, ext)
    return (out_dir or src.parent) / f"{src.stem}{suffix}{ext}"


def collect_inputs(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(f for f in p.rglob("*") if f.suffix.lower() in AUDIO_EXTS)
        elif p.is_file():
            files.append(p)
        else:
            print(f"warning: not found: {p}", file=sys.stderr)
    return files


def main() -> int:
    ap = argparse.ArgumentParser(description="Remove the drum track from songs.")
    ap.add_argument("inputs", nargs="+", help="audio files or folders")
    ap.add_argument("-o", "--out-dir", type=Path, help="output folder (default: next to input)")
    ap.add_argument("-f", "--format", help="output format, e.g. mp3, wav, flac (default: same as input)")
    ap.add_argument("-m", "--model", default="htdemucs_ft",
                    help="Demucs model: htdemucs_ft (best, default), htdemucs (faster), mdx_extra ...")
    ap.add_argument("-d", "--device", default=None, help="cuda / cpu (default: auto)")
    ap.add_argument("--shifts", type=int, default=1,
                    help="random-shift passes averaged together; 2-5 = slightly better, slower")
    ap.add_argument("--overlap", type=float, default=0.25, help="segment overlap (default 0.25)")
    ap.add_argument("--keep-drums", action="store_true", help="also write the isolated drum stem")
    args = ap.parse_args()

    files = collect_inputs(args.inputs)
    if not files:
        print("No input files.", file=sys.stderr)
        return 1
    if args.out_dir:
        args.out_dir.mkdir(parents=True, exist_ok=True)

    import torch
    device = args.device or ("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Loading model {args.model} on {device} ...")
    model = load_model(args.model)
    sr = model.samplerate

    failed = 0
    for n, src in enumerate(files, 1):
        print(f"[{n}/{len(files)}] {src}")
        t0 = time.time()
        try:
            in_sr, in_ch = probe(src)
            mix = decode(src, sr)
            drums = separate_drums(model, mix, device, args.shifts, args.overlap)
            # No gain change: the original level is kept exactly as-is.
            result = mix - drums

            out = output_path(src, args.out_dir, args.format, " (drumless)")
            encode(result, sr, out, src, in_sr, in_ch)
            print(f"    -> {out}  ({time.time() - t0:.1f}s)")
            if args.keep_drums:
                dout = output_path(src, args.out_dir, args.format, " (drums)")
                encode(drums, sr, dout, src, in_sr, in_ch)
                print(f"    -> {dout}")
        except Exception as e:  # keep going with the rest of a batch
            failed += 1
            print(f"    FAILED: {e}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
