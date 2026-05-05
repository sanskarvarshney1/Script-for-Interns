#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════════╗
║          SR-226  Voice Over QA & Auto-Fix Pipeline              ║
║   Analyses, fixes, and reports on batches of VO recordings      ║
╚══════════════════════════════════════════════════════════════════╝

Usage:
    python vo_pipeline.py  <input_folder>  [--output processed] [--report reports]
"""

import os, sys, shutil, warnings, argparse
import subprocess, logging
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import numpy as np
import soundfile as sf
import librosa
import librosa.effects
import noisereduce as nr
from scipy.ndimage import median_filter

import openpyxl
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter

warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────────────────────────────────────
# PIPELINE CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────
CFG = {
    "target_sr"              : 44100,
    "target_bit_depth"       : 16,
    "noise_prop_decrease"    : 0.80,
    "snr_warn_db"            : 22,
    "snr_reject_db"          : 10,
    "clip_threshold"         : 0.975,
    "hard_clip_ratio"        : 0.04,
    "click_spike_factor"     : 4.5,
    "click_reject_count"     : 80,
    "reverb_mild_threshold"  : 0.15,
    "reverb_heavy_threshold" : 0.38,
    "max_silence_sec"        : 0.85,
    "hf_content_min_ratio"   : 0.0008,
    "target_rms_db"          : -18.0,
    "max_gain_db"            : 12,
    "rms_low_warn_db"        : -32,
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.FileHandler("pipeline.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("vo_pipeline")

@dataclass
class QAResult:
    filename    : str
    status      : str  = "PASS"
    duration_s  : float = 0.0
    orig_sr     : int   = 0
    channels    : int   = 1
    snr_db      : float = 0.0
    peak_dbfs   : float = 0.0
    rms_dbfs    : float = 0.0
    clip_ratio  : float = 0.0
    reverb_score: float = 0.0
    click_count : int   = 0
    long_pauses : int   = 0
    hf_ok       : bool  = True
    issues_found  : List[str] = field(default_factory=list)
    fixes_applied : List[str] = field(default_factory=list)
    unfixable     : List[str] = field(default_factory=list)
    rejection_reason: str = ""

def db(value: float, ref: float = 1.0) -> float:
    return 20.0 * np.log10(max(abs(value), 1e-12) / ref)

def load_audio(filepath: str) -> Tuple[np.ndarray, int]:
    path = Path(filepath)
    # FIX APPLIED HERE: Changed from "/tmp" to "." for Windows compatibility 
    tmp_wav = Path(".") / (path.stem + "_tmp_load.wav")

    subprocess.run(
        ["ffmpeg", "-y", "-i", str(path),
         "-ac", "1",
         "-acodec", "pcm_s16le",
         str(tmp_wav)],
        capture_output=True, check=True,
    )
    y, sr = sf.read(str(tmp_wav), dtype="float32", always_2d=False)
    tmp_wav.unlink(missing_ok=True)
    return y, sr

def save_wav_16bit(y: np.ndarray, sr: int, path: str) -> None:
    y = np.clip(y, -1.0, 1.0)
    y_int16 = (y * 32767).astype(np.int16)
    sf.write(path, y_int16, sr, subtype="PCM_16")

def analyse_snr(y: np.ndarray, sr: int) -> float:
    flen = int(0.025 * sr)
    hop  = int(0.010 * sr)
    rms  = librosa.feature.rms(y=y, frame_length=flen, hop_length=hop)[0]
    rms_sorted = np.sort(rms)
    n10  = max(1, len(rms_sorted) // 10)
    noise_rms  = np.mean(rms_sorted[:n10])
    signal_rms = np.mean(rms_sorted[len(rms_sorted) // 2:])
    if noise_rms < 1e-12: return 60.0
    return float(np.clip(20 * np.log10(signal_rms / noise_rms), 0, 80))

def analyse_clipping(y: np.ndarray, threshold: float = 0.975) -> Tuple[bool, float, float]:
    peak       = float(np.max(np.abs(y)))
    n_clipped  = int(np.sum(np.abs(y) >= threshold))
    ratio      = n_clipped / max(len(y), 1)
    return (peak >= threshold), ratio, db(peak)

def analyse_clicks(y: np.ndarray, sr: int, spike: float = 4.5) -> Tuple[bool, int]:
    flen = int(0.005 * sr)
    hop  = flen // 2
    rms  = librosa.feature.rms(y=y, frame_length=flen, hop_length=hop)[0]
    med  = median_filter(rms, size=31)
    ratio = rms / (med + 1e-12)
    count = int(np.sum(ratio > spike))
    return count > 5, count

def analyse_reverb(y: np.ndarray, sr: int) -> Tuple[bool, float]:
    flen, hop = int(0.040 * sr), int(0.040 * sr)
    rms = librosa.feature.rms(y=y, frame_length=flen, hop_length=hop)[0]
    score = 0
    for i in range(1, len(rms) - 4):
        if rms[i - 1] > rms[i] * 1.5:
            decay = (rms[i] - rms[i + 3]) / (rms[i] + 1e-12)
            if decay < 0.25: score += 1
    ratio = score / max(len(rms), 1)
    return ratio > CFG["reverb_mild_threshold"], float(ratio)

def analyse_pauses(y: np.ndarray, sr: int, max_sec: float = 0.85) -> Tuple[bool, int, float]:
    try:
        intervals = librosa.effects.split(y, top_db=42)
    except: return False, 0, 0.0
    if len(intervals) < 2: return False, 0, 0.0
    pauses = [(intervals[i][0] - intervals[i - 1][1]) / sr for i in range(1, len(intervals))]
    pauses = [p for p in pauses if p > max_sec]
    return len(pauses) > 2, len(pauses), max(pauses) if pauses else 0.0

def analyse_hf_content(y: np.ndarray, sr: int) -> bool:
    if sr < 44100: return False
    n = min(len(y), sr * 3)
    fft = np.abs(np.fft.rfft(y[:n]))
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    mask = freqs > 19000
    if not np.any(mask): return False
    return (np.mean(fft[mask]) / (np.mean(fft) + 1e-12)) > CFG["hf_content_min_ratio"]

def fix_resample(y: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
    return librosa.resample(y, orig_sr=orig_sr, target_sr=target_sr) if orig_sr != target_sr else y

def fix_noise_reduction(y: np.ndarray, sr: int) -> np.ndarray:
    noise_sample = y[:int(0.5 * sr)]
    stationary = np.max(np.abs(noise_sample)) < 0.08
    prop = CFG["noise_prop_decrease"] if stationary else CFG["noise_prop_decrease"] * 0.6
    return nr.reduce_noise(y=y, sr=sr, y_noise=noise_sample if stationary else None, prop_decrease=prop, stationary=stationary)

def fix_clipping(y: np.ndarray) -> np.ndarray:
    if np.max(np.abs(y)) >= CFG["clip_threshold"]:
        y = np.tanh(y * 0.88) * 0.92
        if np.max(np.abs(y)) > 1e-6: y = y / np.max(np.abs(y)) * 0.92
    return y

def fix_clicks(y: np.ndarray, sr: int) -> np.ndarray:
    flen, hop = int(0.005 * sr), int(0.0025 * sr)
    rms = librosa.feature.rms(y=y, frame_length=flen, hop_length=hop)[0]
    ratio = rms / (median_filter(rms, size=31) + 1e-12)
    y_out = y.copy()
    for i, r in enumerate(ratio):
        if r > CFG["click_spike_factor"]:
            c = i * hop + flen // 2
            s, e = max(int(0.002*sr), c - int(0.003*sr)), min(len(y)-int(0.002*sr), c + int(0.003*sr))
            if s < e: y_out[s:e] = np.linspace(y[s], y[e - 1], e - s)
    return y_out

def fix_reverb_mild(y: np.ndarray, sr: int) -> np.ndarray:
    D = librosa.stft(y, n_fft=2048, hop_length=512)
    mag, phs = np.abs(D), np.angle(D)
    min_mag = np.percentile(mag, 5, axis=1, keepdims=True)
    D_out = np.maximum(mag - 1.5 * min_mag, 0.1 * mag) * np.exp(1j * phs)
    return librosa.istft(D_out, hop_length=512, length=len(y))

def fix_pauses(y: np.ndarray, sr: int) -> np.ndarray:
    try: intervals = librosa.effects.split(y, top_db=42)
    except: return y
    if len(intervals) == 0: return y
    ms, kl, kt = int(CFG["max_silence_sec"] * sr), int(0.25 * sr), int(0.25 * sr)
    parts = [y[:min(intervals[0][0], kl)]] if intervals[0][0] > 0 else []
    for i, (s, e) in enumerate(intervals):
        parts.append(y[s:e])
        if i < len(intervals) - 1: parts.append(np.zeros(min(intervals[i+1][0] - e, ms), dtype=y.dtype))
    if intervals[-1][1] < len(y): parts.append(y[intervals[-1][1]: intervals[-1][1] + min(len(y)-intervals[-1][1], kt)])
    return np.concatenate(parts)

def fix_normalize(y: np.ndarray) -> np.ndarray:
    rms = np.sqrt(np.mean(y ** 2))
    if rms < 1e-12: return y
    y *= min(10 ** (CFG["target_rms_db"] / 20) / rms, 10 ** (CFG["max_gain_db"] / 20))
    if np.max(np.abs(y)) > 0.93: y *= (0.93 / np.max(np.abs(y)))
    return y

def process_file(filepath: str) -> Tuple[QAResult, Optional[np.ndarray], int]:
    fname = Path(filepath).name
    qa = QAResult(filename=fname)
    log.info(f"▶  {fname}")
    try: y, sr = load_audio(filepath)
    except Exception as exc:
        qa.status, qa.unfixable, qa.rejection_reason = "REJECTED", [f"Load error: {exc}"], "File unreadable"
        return qa, None, 0
    qa.orig_sr, qa.duration_s = sr, len(y) / sr
    if sr not in (44100, 48000): qa.issues_found.append(f"SR: {sr} Hz")
    qa.snr_db = analyse_snr(y, sr)
    if qa.snr_db < CFG["snr_reject_db"]: qa.unfixable.append("Low SNR")
    elif qa.snr_db < CFG["snr_warn_db"]: qa.issues_found.append("Noisy")
    has_clip, clip_ratio, peak_dbfs = analyse_clipping(y)
    qa.clip_ratio, qa.peak_dbfs = clip_ratio, peak_dbfs
    if has_clip:
        if clip_ratio > CFG["hard_clip_ratio"]: qa.unfixable.append("Hard Clip")
        else: qa.issues_found.append("Minor Clip")
    has_clicks, click_count = analyse_clicks(y, sr)
    qa.click_count = click_count
    if has_clicks:
        if click_count > CFG["click_reject_count"]: qa.unfixable.append("Excess Clicks")
        else: qa.issues_found.append("Clicks")
    has_reverb, reverb_score = analyse_reverb(y, sr)
    qa.reverb_score = reverb_score
    if reverb_score > CFG["reverb_heavy_threshold"]: qa.unfixable.append("Heavy Reverb")
    elif has_reverb: qa.issues_found.append("Mild Reverb")
    has_p, n_p, _ = analyse_pauses(y, sr)
    qa.long_pauses = n_p
    if has_p: qa.issues_found.append("Long Pauses")
    qa.hf_ok = analyse_hf_content(y, sr)
    if not qa.hf_ok and sr >= 44100: qa.issues_found.append("Low HF")
    qa.rms_dbfs = db(np.sqrt(np.mean(y ** 2)))
    if qa.unfixable:
        qa.status, qa.rejection_reason = "REJECTED", " | ".join(qa.unfixable)
        return qa, None, sr
    y_out, tsr = y.copy(), CFG["target_sr"]
    if sr != tsr: y_out, sr = fix_resample(y_out, sr, tsr), tsr
    if qa.snr_db < 38: y_out = fix_noise_reduction(y_out, sr)
    if has_clip: y_out = fix_clipping(y_out)
    if has_clicks: y_out = fix_clicks(y_out, sr)
    if has_reverb: y_out = fix_reverb_mild(y_out, sr)
    if has_p: y_out = fix_pauses(y_out, sr)
    y_out = fix_normalize(y_out)
    qa.status = "FIXED" if qa.issues_found else "PASS"
    return qa, y_out, sr

def _cell(ws, row, col, value="", fill=None, font=None, align=None):
    c = ws.cell(row=row, column=col, value=value)
    if fill: c.fill = fill
    if font: c.font = font
    if align: c.alignment = align
    return c

def generate_excel_report(results: List[QAResult], output_path: str) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "QA Summary"
    C_DARK, C_HEADER, C_BLUE = PatternFill("solid", fgColor="1A252F"), PatternFill("solid", fgColor="2C3E50"), PatternFill("solid", fgColor="AED6F1")
    F_TITLE, F_HEAD, F_NORM = Font(bold=True, size=14, color="FFFFFF"), Font(bold=True, size=10, color="FFFFFF"), Font(size=10)
    A_CTR, A_LEFT = Alignment(horizontal="center", vertical="center", wrap_text=True), Alignment(horizontal="left", vertical="top", wrap_text=True)
    ws.merge_cells("A1:N1")
    _cell(ws, 1, 1, f"SR-226 VO QA Report · {datetime.now():%d %b %Y %H:%M}", C_DARK, F_TITLE, A_CTR)
    COLS = [("File Name", 30), ("Status", 10), ("Duration (s)", 12), ("SR (Hz)", 12), ("SNR (dB)", 10), ("Peak", 11), ("Clip %", 10), ("Clicks", 9), ("Reverb", 13), ("HF", 11), ("Pauses", 12), ("Issues", 48), ("Fixes", 48), ("Action", 22)]
    for col, (h, w) in enumerate(COLS, 1):
        _cell(ws, 3, col, h, C_HEADER, F_HEAD, A_CTR)
        ws.column_dimensions[get_column_letter(col)].width = w
    for row_i, qa in enumerate(results, 4):
        vals = [qa.filename, qa.status, f"{qa.duration_s:.1f}", str(qa.orig_sr), f"{qa.snr_db:.1f}", f"{qa.peak_dbfs:.1f}", f"{qa.clip_ratio*100:.2f}", str(qa.click_count), f"{qa.reverb_score:.3f}", "OK" if qa.hf_ok else "LOW", str(qa.long_pauses), "\n".join(qa.issues_found), "\n".join(qa.fixes_applied), "Ready" if qa.status != "REJECTED" else "RE-RECORD"]
        for col, val in enumerate(vals, 1): _cell(ws, row_i, col, val, None, F_NORM, A_LEFT)
    wb.save(output_path)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    args = parser.parse_args()
    in_dir, out_dir, rep_dir = Path(args.input), Path("processed_audio"), Path("qa_reports")
    out_dir.mkdir(exist_ok=True); rep_dir.mkdir(exist_ok=True)
    audio_files = sorted([f for f in in_dir.iterdir() if f.suffix.lower() in {".wav", ".mp3", ".flac", ".m4a"}])
    results = []
    for fp in audio_files:
        qa, y_fixed, sr_fixed = process_file(str(fp))
        results.append(qa)
        if y_fixed is not None: save_wav_16bit(y_fixed, sr_fixed, str(out_dir / (fp.stem + "_processed.wav")))
    generate_excel_report(results, str(rep_dir / f"SR226_QA_{datetime.now():%Y%m%d_%H%M%S}.xlsx"))

if __name__ == "__main__":
    main()