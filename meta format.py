import os
import pandas as pd
from pydub import AudioSegment

ROOT_FOLDER = r"D:\Mcgence_Script\SR_415"
OUTPUT_EXCEL = r"D:\Mcgence_Script\SR_415\Final_Metadata.xlsx"

data = []
serial_no = 1

def format_duration(ms):
    total_seconds = int(ms / 1000)
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    return f"{hours}:{minutes:02}:{seconds:02}"

def format_frequency(rate):
    return f"{int(rate/1000)} KHz"

for folder in os.listdir(ROOT_FOLDER):
    folder_path = os.path.join(ROOT_FOLDER, folder)

    if os.path.isdir(folder_path):
        language = folder  # e.g. US-En

        for file in os.listdir(folder_path):
            if file.lower().endswith(".wav"):
                file_path = os.path.join(folder_path, file)

                try:
                    audio = AudioSegment.from_file(file_path)

                    duration = format_duration(len(audio))
                    frequency = format_frequency(audio.frame_rate)
                    channel = "Mono" if audio.channels == 1 else "Stereo"

                    data.append([
                        serial_no,
                        language,
                        file.replace(".wav", ""),  # Audio name (no extension)
                        file,                      # Audio URL (same as file)
                        frequency,
                        channel,
                        duration
                    ])

                    serial_no += 1

                except Exception as e:
                    print(f"Error: {file} -> {e}")

# Create DataFrame with exact column names
df = pd.DataFrame(data, columns=[
    "S No",
    "Language",
    "Audio name",
    "Audio URL",
    "Frequency",
    "Channel",
    "Duration"
])

# Save Excel
df.to_excel(OUTPUT_EXCEL, index=False)

print("✅ Excel created:", OUTPUT_EXCEL)