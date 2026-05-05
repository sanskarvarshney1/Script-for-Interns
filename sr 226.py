import os
import sys
from pydub import AudioSegment

def process_full_length_diarization(speech_path, noise_path, output_path):
    # --- 1. ERROR CHECKING ---
    if not os.path.exists(speech_path):
        print(f"[ERROR] Cannot find speech file: {speech_path}")
        sys.exit(1)
    if not os.path.exists(noise_path):
        print(f"[ERROR] Cannot find noise file: {noise_path}")
        sys.exit(1)

    print("1. Loading audio files...")
    speech = AudioSegment.from_file(speech_path)
    noise = AudioSegment.from_file(noise_path)

    # --- 2. FIX PANNING AND TELEPHONY ---
    print("2. Forcing Mono (headset fix) and applying telephony filters...")
    # set_channels(1) ensures the audio plays equally in both left/right ears
    speech = speech.set_channels(1).set_frame_rate(8000).high_pass_filter(300).low_pass_filter(3400)
    noise = noise.set_channels(1).set_frame_rate(8000)

    # Normalize volume
    speech = speech.apply_gain(-3.0 - speech.dBFS)

    # --- 3. CREATE OVERLAPS WITHOUT LOSING LENGTH ---
    print("3. Generating overlapping speech while keeping full duration...")
    base_track = speech
    
    # We will copy snippets from later in the audio and overlay them early on
    # to simulate interruptions. We drop the volume by 3dB to sound slightly distant.
    
    # Check if the file is long enough to safely extract these segments
    if len(speech) > 300000: # 300,000 ms = 5 minutes
        # Extract snippets (start_ms : end_ms)
        snip1 = speech[120000:125000] - 3  # 5 seconds from the 2-minute mark
        snip2 = speech[240000:246000] - 3  # 6 seconds from the 4-minute mark
        snip3 = speech[300000:305000] - 3  # 5 seconds from the 5-minute mark
        snip4 = speech[360000:364000] - 3  # 4 seconds from the 6-minute mark
        
        # Overlay the snippets at specific points to create the "overlap" requirement
        base_track = base_track.overlay(snip1, position=45000)   # Insert interruption at 0:45
        base_track = base_track.overlay(snip2, position=105000)  # Insert interruption at 1:45
        base_track = base_track.overlay(snip3, position=180000)  # Insert interruption at 3:00
        base_track = base_track.overlay(snip4, position=270000)  # Insert interruption at 4:30
    else:
        print("Warning: Speech file too short to add multiple complex overlaps.")

    # --- 4. MIX NOISE ---
    print("4. Balancing background noise to match new track length...")
    # Ensure noise track is exactly the same length as the 10-minute speech track
    if len(noise) < len(base_track):
        noise = noise * ((len(base_track) // len(noise)) + 1)
    noise = noise[:len(base_track)]

    # Adjust noise volume so speech is clearly heard over the traffic (12dB SNR)
    noise_gain = (base_track.dBFS - 12) - noise.dBFS
    noise = noise.apply_gain(noise_gain)

    # --- 5. EXPORT ---
    print("5. Exporting full-length fixed audio...")
    final_audio = base_track.overlay(noise)
    final_audio.export(output_path, format="wav")
    
    # Calculate final minutes and seconds for the success message
    final_length_secs = len(final_audio) // 1000
    mins = final_length_secs // 60
    secs = final_length_secs % 60
    print(f"\n[SUCCESS] Audio saved! Final Length: {mins:02d}:{secs:02d}")
    print(f"Location: {output_path}")

if __name__ == "__main__":
    base_dir = r"D:\Mcgence_Script\noise"
    
    # Your exact file names from the screenshot
    speech_file = os.path.join(base_dir, "it-IT-Human-Conversation-sample-001.wav")
    noise_file = os.path.join(base_dir, "Sound of traffic, A Traffic noise, Traffic Shor, Non Stop Traffic.mp3")
    
    # Output file name
    output_file = os.path.join(base_dir, "Full_Length_Golden_Set.wav")

    process_full_length_diarization(speech_file, noise_file, output_file)