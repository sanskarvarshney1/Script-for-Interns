import os
from pydub import AudioSegment

ROOT_FOLDER = r"D:\Mcgence_Script\SR_415"
CHUNK_MS = 36 * 1000

def process_folder(folder_path):
    folder_name = os.path.basename(folder_path)
    code = folder_name.replace("-", "_")

    counter = 1  # continuous numbering per folder

    for file in os.listdir(folder_path):
        if file.lower().endswith((".wav", ".mp3", ".flac")):
            path = os.path.join(folder_path, file)
            audio = AudioSegment.from_file(path)

            total_chunks = len(audio) // CHUNK_MS

            for i in range(total_chunks):
                start = i * CHUNK_MS
                end = start + CHUNK_MS

                chunk = audio[start:end]

                name = f"{code}_Call_Center_{str(counter).zfill(2)}.wav"
                out_path = os.path.join(folder_path, name)

                chunk.export(out_path, format="wav")
                counter += 1

    print(f"{folder_name} done!")

for folder in os.listdir(ROOT_FOLDER):
    folder_path = os.path.join(ROOT_FOLDER, folder)
    if os.path.isdir(folder_path):
        process_folder(folder_path)

print("✅ All folders processed")