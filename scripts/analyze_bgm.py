#!/usr/bin/env python3
"""
Normalize any audio track to -14 LUFS 48kHz stereo WAV and extract BPM,
onset peak timestamps, and 2-second RMS energy envelope into beats.json.

Usage:
  python3 analyze_bgm.py --input track.mp3 --out ./work/bgm [--ffmpeg ffmpeg] [--fps 30]
"""
import argparse
import json
import subprocess
import wave
import numpy as np
from scipy.signal import find_peaks
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--fps", type=int, default=30)
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    bgm_wav = out_dir / "bgm.wav"

    subprocess.check_call([
        args.ffmpeg, "-y", "-v", "error", "-i", args.input,
        "-af", "loudnorm=I=-14:TP=-1.0:LRA=11",
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(bgm_wav),
    ])

    with wave.open(str(bgm_wav), "rb") as wf:
        sr = wf.getframerate()
        n_ch = wf.getnchannels()
        raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        mono = raw.reshape(-1, n_ch).mean(axis=1)

    dur = len(mono) / sr
    hop = int(sr * 0.01)
    n_fft = 2048
    hann = np.hanning(n_fft)
    flux, rms, times = [], [], []
    prev_sp = None

    for s in range(0, len(mono) - n_fft, hop):
        frame = mono[s:s + n_fft]
        r = float(np.sqrt(np.mean(frame ** 2) + 1e-12))
        sp = np.abs(np.fft.rfft(frame * hann))
        if prev_sp is not None:
            flux.append(float(np.sum(np.maximum(0.0, sp - prev_sp))))
            rms.append(r)
            times.append(s / sr)
        prev_sp = sp

    flux = np.array(flux)
    rms = np.array(rms)
    times = np.array(times)

    f_norm = flux - np.mean(flux)
    ac = np.correlate(f_norm, f_norm, mode="full")[len(f_norm) - 1:]
    min_lag, max_lag = 35, 100
    best_lag = min_lag + int(np.argmax(ac[min_lag:max_lag + 1]))
    est_bpm = 60.0 / (best_lag * 0.01)

    peaks, _ = find_peaks(flux, height=np.percentile(flux, 62), distance=35, prominence=np.percentile(flux, 50) * 0.4)
    peak_times = [round(float(times[p]), 3) for p in peaks]

    out = {
        "duration": round(dur, 3),
        "fps": args.fps,
        "total_frames": int(round(dur * args.fps)),
        "estimated_bpm": round(est_bpm, 2),
        "beat_interval_sec": round(best_lag * 0.01, 4),
        "onset_peaks": peak_times,
        "rms_2s": [
            {"t": sec, "rms": round(float(rms[(times >= sec) & (times < sec + 2)].mean()), 4)}
            for sec in range(0, int(dur), 2) if np.any((times >= sec) & (times < sec + 2))
        ],
    }
    (out_dir / "beats.json").write_text(json.dumps(out, indent=2))
    print(f"Duration={dur:.2f}s ({out['total_frames']}f @ {args.fps}fps), BPM~={est_bpm:.1f}, beats={len(peak_times)}")


if __name__ == "__main__":
    main()
