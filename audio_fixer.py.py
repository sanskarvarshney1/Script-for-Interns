import os
import subprocess
from pathlib import Path

# --- CONFIGURATION ---
INPUT_DIR = r"C:\Sanskar\Mcgence_Script\Wav convert"
OUTPUT_DIR = os.path.join(INPUT_DIR, "Processed_WAVs")

# Supported input formats
EXTENSIONS = {'.mp3', '.mp4', '.m4a', '.wav', '.aac', '.flac', '.ogg'}

def create_output_dir():
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)
        print(f"Created output directory: {OUTPUT_DIR}")

def process_audio(input_file, output_file):
    """
    Applies a GENTLE FFmpeg filter chain to clean audio while keeping it human.
    """
    
    # --- THE NATURAL FILTER CHAIN ---
    # 1. highpass: Gently removes low frequency rumble.
    # 2. afftdn: MILD noise reduction (-12dB instead of -25dB) to avoid robotic artifacts.
    # 3. adeclick: Removes lip smacking and clicks.
    # 4. adeclip: Restores wave peaks to mitigate hard clipping.
    # 5. silenceremove: Caps silences at 1.5 seconds for a comfortable, human breathing room.
    # 6. loudnorm: Smooth broadcast-standard volume leveling.
    # Note: 'atempo' (speed increase) has been completely removed.
    
    audio_filters = (
        "highpass=f=80,"                 
        "afftdn=nf=-12,"                 
        "adeclick,"                      
        "adeclip,"                       
        "silenceremove=stop_periods=-1:stop_duration=1.5:stop_threshold=-45dB," 
        "loudnorm=I=-16:LRA=11:TP=-1.5"  
    )

    # FFmpeg command builder
    command = [
        "ffmpeg",
        "-y",                   
        "-i", str(input_file),  
        "-vn",                  
        "-af", audio_filters,   
        "-c:a", "pcm_s16le",    
        "-ar", "44100",         
        str(output_file)        
    ]

    try:
        print(f"Processing: {input_file.name}...")
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        print(f"  [SUCCESS] Saved as -> {output_file.name}")
    except subprocess.CalledProcessError:
        print(f"  [ERROR] Failed to process {input_file.name}. Is FFmpeg installed and in your PATH?")
    except FileNotFoundError:
        print("  [ERROR] FFmpeg not found on the system. Please install FFmpeg.")

def main():
    create_output_dir()
    
    target_dir = Path(INPUT_DIR)
    if not target_dir.exists():
        print(f"Error: The directory {INPUT_DIR} does not exist.")
        return

    # Scan directory for valid media files
    files_to_process = [f for f in target_dir.iterdir() if f.is_file() and f.suffix.lower() in EXTENSIONS]
    
    if not files_to_process:
        print(f"No valid audio/video files found in {INPUT_DIR}")
        return

    print(f"Found {len(files_to_process)} files to process. Starting natural batch enhancement...\n")
    print("-" * 50)

    for filepath in files_to_process:
        output_filepath = Path(OUTPUT_DIR) / f"{filepath.stem}_perfected.wav"
        process_audio(filepath, output_filepath)
        
    print("-" * 50)
    print("Batch processing complete! Check the 'Processed_WAVs' folder.")

if __name__ == "__main__":
    main()