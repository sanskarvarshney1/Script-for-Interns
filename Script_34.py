import os
import librosa
import numpy as np
import soundfile as sf
from scipy.signal import butter, lfilter

# ===== PATH =====
INPUT_FOLDER = r"D:\Mcgence_Script\sr_379"
OUTPUT_FOLDER = os.path.join(INPUT_FOLDER, "final_output")

os.makedirs(OUTPUT_FOLDER, exist_ok=True)

TARGET_SR = 8000
LOWCUT = 300.0
HIGHCUT = 3400.0

# ===== FILTER =====
def bandpass_filter(data, sr, lowcut, highcut, order=5):
    nyquist = 0.5 * sr
    low = lowcut / nyquist
    high = highcut / nyquist
    b, a = butter(order, [low, high], btype='band')
    return lfilter(b, a, data)

# ===== NORMALIZE =====
def normalize(audio):
    max_val = np.max(np.abs(audio))
    if max_val > 0:
        audio = audio / max_val
    return audio

# ===== PROCESS =====
for file in os.listdir(INPUT_FOLDER):
    if file.endswith(".wav"):

        try:
            input_path = os.path.join(INPUT_FOLDER, file)

            # Load (stereo → mono automatically)
            audio, sr = librosa.load(input_path, sr=None, mono=True)

            # Resample to 8kHz
            if sr != TARGET_SR:
                audio = librosa.resample(audio, orig_sr=sr, target_sr=TARGET_SR)

            # Apply telephony filter
            audio = bandpass_filter(audio, TARGET_SR, LOWCUT, HIGHCUT)

            # Normalize
            audio = normalize(audio)

            # Save
            output_name = os.path.splitext(file)[0] + "_final.wav"
            output_path = os.path.join(OUTPUT_FOLDER, output_name)

            sf.write(output_path, audio, TARGET_SR)

            print(f"✅ Done: {output_name}")

        except Exception as e:
            print(f"❌ Error: {file} -> {e}")
