import os
import subprocess
from pathlib import Path

# --- Configuration ---
# Your original folder containing the nested audio files
INPUT_DIR = r"D:\Mcgence_Script\folder wav convert"

# The script will create this new separate folder. 
# It will mirror your original sub-folder structure inside this directory.
OUTPUT_DIR = r"D:\Mcgence_Script\folder_wav_converted"

# Audio extensions the script will look for (add more if needed)
AUDIO_EXTENSIONS = {'.aac', '.m4a', '.mp3', '.ogg', '.flac', '.wma', '.wav'}

def convert_audio():
    input_path = Path(INPUT_DIR)
    output_path = Path(OUTPUT_DIR)

    if not input_path.exists():
        print(f"Error: The input directory '{INPUT_DIR}' does not exist.")
        return

    # Create the new output base directory if it doesn't exist
    output_path.mkdir(parents=True, exist_ok=True)

    # rglog('*') recursively searches all folders and subfolders
    for file_path in input_path.rglob('*'):
        if file_path.is_file() and file_path.suffix.lower() in AUDIO_EXTENSIONS:
            
            # 1. Figure out the sub-folder path relative to the base directory
            relative_path = file_path.relative_to(input_path)
            
            # 2. Recreate that exact sub-folder structure in the new Output Directory
            target_dir = output_path / relative_path.parent
            target_dir.mkdir(parents=True, exist_ok=True)
            
            # 3. Define the new .wav file name
            target_file = target_dir / (file_path.stem + '.wav')

            # Skip if the file was already converted in a previous run
            if target_file.exists():
                print(f"Skipping (already exists): {target_file.name}")
                continue

            print(f"Converting: {file_path.name} ...")
            
            # 4. Command to trigger FFmpeg for the conversion
            command = [
                'ffmpeg',
                '-y',                  # Overwrite output files automatically if needed
                '-i', str(file_path),  # The input file
                str(target_file)       # The output .wav file
            ]

            try:
                # Run the conversion quietly
                subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
                print(f"  -> Saved to: {target_file}")
            except subprocess.CalledProcessError as e:
                print(f"  -> Error converting {file_path.name}: {e}")
            except FileNotFoundError:
                print("\n[CRITICAL ERROR] FFmpeg is not installed or not added to your Windows Environment Variables (PATH).")
                print("Please install FFmpeg and restart your terminal.")
                return

if __name__ == "__main__":
    print("Starting batch conversion process...")
    convert_audio()
    print("\nProcess complete!")