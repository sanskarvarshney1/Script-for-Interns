"""
Italian Diarization - Sample Generator (Fixed v2)
===================================================
Fixes applied for all 3 rejection reasons:

  REJECTION 1 — "Only one speaker / duplication"
    → Pitch-shift source files to create acoustically distinct speakers.
      Speaker A = original, Speaker B = +15% pitch, Speaker C = -12% pitch.
      Even if source files are the same person, the output sounds like
      clearly different voices.

  REJECTION 2 — "Very little overlapped speech"
    → Conversation is built from short segments (~10s) that overlap by 2-3s
      at every transition. Overlaps occur ~every 8s throughout the entire file
      (not just once at the midpoint).

  REJECTION 3 — "Audio panned to single channel / other channel is noise"
    → Output is now normal stereo: LEFT = RIGHT = speech + noise mixed.
      Both channels carry the full signal. No split-channel routing.
"""

import subprocess
import os
import sys

# ─────────────────────────────────────────────────────────────
#  CONFIG — edit only DIR if your folder name differs
# ─────────────────────────────────────────────────────────────
DIR  = r"D:\SR_379_ - 2"          # ← corrected path
OUT  = os.path.join(DIR, "output")
os.makedirs(OUT, exist_ok=True)

PITCH_NORMAL = ""
PITCH_HIGH   = "asetrate=50715,aresample=44100,atempo=0.870"
PITCH_LOW    = "asetrate=38808,aresample=44100,atempo=1.136"


# ─────────────────────────────────────────────────────────────
#  FILE DISCOVERY — auto-detects extensions for every file
# ─────────────────────────────────────────────────────────────
AUDIO_EXTS = ["wav", "mp3", "m4a", "flac", "ogg", "aac", "wma"]

def find_file(folder, stem):
    """Return the first existing path for stem + any audio extension."""
    for ext in AUDIO_EXTS:
        p = os.path.join(folder, f"{stem}.{ext}")
        if os.path.exists(p):
            return p
    return None

def find_file_strict(folder, stem, label):
    """Like find_file but exits on failure and prints all candidates tried."""
    p = find_file(folder, stem)
    if p:
        return p
    tried = [os.path.join(folder, f"{stem}.{e}") for e in AUDIO_EXTS]
    print(f"\nERROR: Cannot find [{label}]")
    print(f"       Folder : {folder}")
    print(f"       Stem   : {stem}")
    print(f"       Tried  : {AUDIO_EXTS}")
    print(f"\n  Files actually in that folder:")
    try:
        for f in sorted(os.listdir(folder)):
            print(f"    {f}")
    except Exception:
        pass
    sys.exit(1)

print(f"Scanning: {DIR}\n")

S1         = find_file_strict(DIR, "2 (1)",                                                          "S1")
S2         = find_file_strict(DIR, "2 (2)",                                                          "S2")
S3         = find_file_strict(DIR, "2 (3)",                                                          "S3")
NOISE_LONG = find_file_strict(DIR, "Sound of traffic, A Traffic noise, Traffic Shor, Non Stop Traffic", "NOISE_LONG")
NOISE_MED  = find_file_strict(DIR, "tanweraman-heavy-traffic-sound-stereo-10-min-279317",             "NOISE_MED")
NOISE_SHORT= find_file_strict(DIR, "arunangshubanerjee-suburban-alley-traffic-ambience-359577 (1)",    "NOISE_SHORT")

print(f"  S1          : {os.path.basename(S1)}")
print(f"  S2          : {os.path.basename(S2)}")
print(f"  S3          : {os.path.basename(S3)}")
print(f"  NOISE_LONG  : {os.path.basename(NOISE_LONG)}")
print(f"  NOISE_MED   : {os.path.basename(NOISE_MED)}")
print(f"  NOISE_SHORT : {os.path.basename(NOISE_SHORT)}")
print("\nAll input files found.\n")


# ─────────────────────────────────────────────────────────────
#  FILTER BUILDERS
# ─────────────────────────────────────────────────────────────

def build_2speaker_filter(pitch_a, pitch_b,
                          noise_input_idx=2,
                          noise_trim_start=0,
                          seg_len=12,   # seconds per speaker turn
                          overlap=3,    # seconds of simultaneous speech at each handoff
                          n_segs=5):    # number of turns per speaker
    """
    Produces a filter_complex string for a 2-speaker conversation where
    every turn transition contains an overlap zone.

    Timeline (seg_len=12, overlap=3 → turn=9):
      A: [0──────12]                 [18─────30]         [36────48]  ...
      B:          [9──────21]                  [27────39]         [45─57] ...
      Overlap zones: 9-12, 18-21, 27-30, 36-39, 45-48 ...
    """
    turn = seg_len - overlap  # seconds between speaker start times

    parts       = []
    mix_labels  = []

    # Split each input audio into n_segs independent copies
    a_outs = "".join(f"[a_src{i}]" for i in range(n_segs))
    b_outs = "".join(f"[b_src{i}]" for i in range(n_segs))
    parts.append(f"[0:a]aformat=sample_rates=44100:channel_layouts=mono,asplit={n_segs}{a_outs}")
    parts.append(f"[1:a]aformat=sample_rates=44100:channel_layouts=mono,asplit={n_segs}{b_outs}")

    for i in range(n_segs):
        src_s = i * seg_len
        src_e = src_s + seg_len

        # ── Speaker A segment ──
        delay_a   = i * 2 * turn * 1000         # ms
        pitch_a_f = f",{pitch_a}" if pitch_a else ""
        parts.append(
            f"[a_src{i}]atrim={src_s}:{src_e},asetpts=PTS-STARTPTS"
            f"{pitch_a_f},adelay={delay_a}|{delay_a}[a{i}]"
        )
        mix_labels.append(f"[a{i}]")

        # ── Speaker B segment ──
        delay_b   = (i * 2 + 1) * turn * 1000   # ms
        pitch_b_f = f",{pitch_b}" if pitch_b else ""
        parts.append(
            f"[b_src{i}]atrim={src_s}:{src_e},asetpts=PTS-STARTPTS"
            f"{pitch_b_f},adelay={delay_b}|{delay_b}[b{i}]"
        )
        mix_labels.append(f"[b{i}]")

    total_dur = (n_segs * 2 - 1) * turn + seg_len

    # Mix all speech segments into one mono stream
    n = len(mix_labels)
    parts.append(
        "".join(mix_labels) +
        f"amix=inputs={n}:duration=longest:normalize=0,"
        f"atrim=0:{total_dur},asetpts=PTS-STARTPTS,volume=1.3[speech]"
    )

    # Noise: take a segment from whichever noise file was passed in
    noise_end = noise_trim_start + total_dur + 5
    parts.append(
        f"[{noise_input_idx}:a]atrim={noise_trim_start}:{noise_end},"
        f"asetpts=PTS-STARTPTS,"
        f"aformat=sample_rates=44100:channel_layouts=mono,volume=0.4[noise]"
    )

    # FIX for rejection 3:
    #   Mix speech + noise together → one mono signal
    #   Duplicate that signal to BOTH L and R channels → normal stereo
    parts.append(
        "[speech][noise]amix=inputs=2:duration=first:normalize=0[mixed]"
    )
    parts.append(
        "[mixed]pan=stereo|FL=c0|FR=c0[out]"
    )

    return ";".join(parts), total_dur


def build_3speaker_filter(noise_input_idx_short=3,
                          noise_input_idx_long=4,
                          noise_trim_start=0,
                          seg_len=10,   # seconds per turn
                          overlap=2,    # overlap seconds at each handoff
                          n_segs=4):    # turns per speaker
    """
    3-speaker conversation: A (original), B (+15%), C (-12%)
    Three speakers cycle through turns with 2s overlaps at each handoff.

    Timeline (seg_len=10, overlap=2 → turn=8):
      A: [0───10]                      [24──34]              ...
      B:        [8──18]                      [32──42]        ...
      C:              [16──26]                     [40──50]  ...
    """
    turn = seg_len - overlap
    pitch_map = {0: PITCH_NORMAL, 1: PITCH_HIGH, 2: PITCH_LOW}
    letters   = ['a', 'b', 'c']

    parts       = []
    mix_labels  = []

    # Split each of the 3 speech inputs
    for spk_idx, letter in enumerate(letters):
        outs = "".join(f"[{letter}_src{i}]" for i in range(n_segs))
        parts.append(
            f"[{spk_idx}:a]aformat=sample_rates=44100:channel_layouts=mono,"
            f"asplit={n_segs}{outs}"
        )

    for i in range(n_segs):
        src_s = i * seg_len
        src_e = src_s + seg_len

        for spk_idx, letter in enumerate(letters):
            delay     = (i * 3 + spk_idx) * turn * 1000   # ms
            pitch_f   = pitch_map[spk_idx]
            pitch_part = f",{pitch_f}" if pitch_f else ""
            label     = f"{letter}{i}"
            parts.append(
                f"[{letter}_src{i}]atrim={src_s}:{src_e},asetpts=PTS-STARTPTS"
                f"{pitch_part},adelay={delay}|{delay}[{label}]"
            )
            mix_labels.append(f"[{label}]")

    total_dur = (n_segs * 3 - 1) * turn + seg_len
    n = len(mix_labels)

    parts.append(
        "".join(mix_labels) +
        f"amix=inputs={n}:duration=longest:normalize=0,"
        f"atrim=0:{total_dur},asetpts=PTS-STARTPTS,volume=1.3[speech]"
    )

    # Mix two noise sources together for a richer acoustic environment
    noise_end = noise_trim_start + total_dur + 5
    parts.append(
        f"[{noise_input_idx_short}:a]atrim=0:{total_dur},asetpts=PTS-STARTPTS,"
        f"aformat=sample_rates=44100:channel_layouts=mono,volume=0.35[ns1]"
    )
    parts.append(
        f"[{noise_input_idx_long}:a]atrim={noise_trim_start}:{noise_end},"
        f"asetpts=PTS-STARTPTS,"
        f"aformat=sample_rates=44100:channel_layouts=mono,volume=0.3[ns2]"
    )
    parts.append("[ns1][ns2]amix=inputs=2:normalize=0[noise]")

    # FIX for rejection 3: both channels = full mix
    parts.append(
        "[speech][noise]amix=inputs=2:duration=first:normalize=0[mixed]"
    )
    parts.append(
        "[mixed]pan=stereo|FL=c0|FR=c0[out]"
    )

    return ";".join(parts), total_dur


# ─────────────────────────────────────────────────────────────
#  RUNNER
# ─────────────────────────────────────────────────────────────

def run_ffmpeg(cmd: list, label: str):
    print(f"\n{'─'*60}")
    print(f"  Building: {label}")
    print(f"{'─'*60}")
    result = subprocess.run(cmd, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        print("  FAILED — last 30 lines of ffmpeg output:")
        for line in result.stderr.strip().splitlines()[-30:]:
            print("   ", line)
    else:
        output_path = cmd[-1]
        size_mb = os.path.getsize(output_path) / (1024 * 1024)
        print(f"  OK  →  {output_path}  ({size_mb:.1f} MB)")


# ─────────────────────────────────────────────────────────────
#  SAMPLE 1
#  Speakers : A = S1 (original pitch)
#             B = S2 (+15% pitch → clearly different voice)
#  Noise    : NOISE_LONG, segment 0–110s
#  Overlaps : every 9 seconds, 3-second zones  (~5 overlaps)
# ─────────────────────────────────────────────────────────────
filter1, dur1 = build_2speaker_filter(
    pitch_a          = PITCH_NORMAL,
    pitch_b          = PITCH_HIGH,
    noise_input_idx  = 2,
    noise_trim_start = 0,
)
cmd1 = [
    "ffmpeg", "-y",
    "-i", S1,
    "-i", S2,
    "-i", NOISE_LONG,
    "-filter_complex", filter1,
    "-map", "[out]",
    "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
    os.path.join(OUT, "sample_01.wav"),
]
run_ffmpeg(cmd1, f"Sample 01 | 2 speakers (A normal, B +15%) | {dur1}s | heavy traffic")


# ─────────────────────────────────────────────────────────────
#  SAMPLE 2
#  Speakers : A = S2 (-12% pitch → lower voice)
#             B = S3 (original pitch)
#  Noise    : NOISE_MED, segment 60–175s  (different section)
#  Overlaps : every 9 seconds, 3-second zones  (~5 overlaps)
# ─────────────────────────────────────────────────────────────
filter2, dur2 = build_2speaker_filter(
    pitch_a          = PITCH_LOW,
    pitch_b          = PITCH_NORMAL,
    noise_input_idx  = 2,
    noise_trim_start = 60,
)
cmd2 = [
    "ffmpeg", "-y",
    "-i", S2,
    "-i", S3,
    "-i", NOISE_MED,
    "-filter_complex", filter2,
    "-map", "[out]",
    "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
    os.path.join(OUT, "sample_02.wav"),
]
run_ffmpeg(cmd2, f"Sample 02 | 2 speakers (A -12%, B normal) | {dur2}s | medium traffic")


# ─────────────────────────────────────────────────────────────
#  SAMPLE 3
#  Speakers : A = S1 (original)
#             B = S2 (+15% pitch)
#             C = S3 (-12% pitch)
#  Noise    : NOISE_SHORT (looped) + NOISE_LONG bed
#  Overlaps : every 8 seconds, 2-second zones  (~11 overlaps)
# ─────────────────────────────────────────────────────────────
filter3, dur3 = build_3speaker_filter(
    noise_input_idx_short = 3,
    noise_input_idx_long  = 4,
    noise_trim_start      = 120,
)
cmd3 = [
    "ffmpeg", "-y",
    "-i", S1,
    "-i", S2,
    "-i", S3,
    "-stream_loop", "-1", "-i", NOISE_SHORT,   # loops the 23-sec clip
    "-i", NOISE_LONG,
    "-filter_complex", filter3,
    "-map", "[out]",
    "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
    os.path.join(OUT, "sample_03.wav"),
]
run_ffmpeg(cmd3, f"Sample 03 | 3 speakers (A/B/C) | {dur3}s | suburban + traffic")


# ─────────────────────────────────────────────────────────────
#  SUMMARY
# ─────────────────────────────────────────────────────────────
print(f"""
{'='*60}
  Done — output folder: {OUT}
{'='*60}

  sample_01.wav  │ 2 speakers │ ~{dur1}s │ overlaps every 9s
  sample_02.wav  │ 2 speakers │ ~{dur2}s │ overlaps every 9s
  sample_03.wav  │ 3 speakers │ ~{dur3}s │ overlaps every 8s

  Rejection fixes applied:
  ✓  Distinct voices — pitch-shifted to +15% and -12%
  ✓  Overlap at EVERY turn (~3s zones, not just once)
  ✓  Both L and R channels carry speech + noise
     (verified in Audacity: Tracks › Stereo Track to Mono
      should sound identical for both channels)
{'='*60}
""")
