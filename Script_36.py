import os
from pydub import AudioSegment

input_folder = r"D:\Mcgence_Script\Wav convert"
output_folder = os.path.join(input_folder, "output_wav")

os.makedirs(output_folder, exist_ok=True)

for file in os.listdir(input_folder):
    if file.lower().endswith((".mp3", ".m4a", ".flac", ".aac", ".wav")):
        try:
            input_path = os.path.join(input_folder, file)
            output_file = os.path.splitext(file)[0] + ".wav"
            output_path = os.path.join(output_folder, output_file)

            audio = AudioSegment.from_file(input_path)

            # Convert to 44kHz Mono WAV
            audio = audio.set_frame_rate(44100).set_channels(1)
            audio.export(output_path, format="wav")

            print(f"✅ Converted: {file}")

        except Exception as e:
            print(f"❌ Error: {file} → {e}")

print("🎯 All files converted to 44kHz Mono WAV!")
