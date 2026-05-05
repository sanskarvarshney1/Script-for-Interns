import os
import wave
import pandas as pd
import time

def extract_audio_metadata(directory_path):
    metadata_list = []
    
    # Loop through all files in the specified directory
    for filename in os.listdir(directory_path):
        # We'll target .wav files as shown in your screenshot
        if filename.lower().endswith('.wav'):
            filepath = os.path.join(directory_path, filename)
            
            try:
                # Open the audio file to read metadata
                with wave.open(filepath, 'rb') as audio:
                    # 1. Channels (Mono/Stereo)
                    channels = audio.getnchannels()
                    channel_str = "Stereo" if channels == 2 else "Mono"
                    
                    # 2. Sampling Rate
                    framerate = audio.getframerate()
                    # Convert to Khz format (e.g., 44100 -> 44 Khz)
                    sampling_rate_str = f"{int(framerate / 1000)} Khz" 
                    
                    # 3. Audio Duration
                    frames = audio.getnframes()
                    duration_in_seconds = frames / float(framerate)
                    # Format to H:MM:SS (e.g., 0:06:27)
                    duration_str = time.strftime('%H:%M:%S', time.gmtime(duration_in_seconds))
                    
                    # Append the extracted data to our list
                    metadata_list.append({
                        "Audio File name": filename,
                        "Audio Duration": duration_str,
                        "Sampling Rate": sampling_rate_str,
                        "Channels": channel_str
                    })
            except Exception as e:
                print(f"Could not process {filename}. Error: {e}")
                
    return pd.DataFrame(metadata_list)

# --- Main Execution ---

# Your target directory
folder_path = r"D:\Mcgence_Script\!Duration Script"

print("Scanning audio files and extracting metadata...")
df = extract_audio_metadata(folder_path)

if not df.empty:
    # Save to Excel in the same directory
    output_file = os.path.join(folder_path, "Extracted_Audio_Metadata.xlsx")
    df.to_excel(output_file, index=False)
    print(f"Success! Excel file saved to: {output_file}")
else:
    print("No valid .wav files were found in the directory.")