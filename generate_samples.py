import subprocess
import os

# --- CONFIGURATION ---
WORKING_DIR = os.getcwd()
DURATION = "120"  # 120 seconds (2 minutes) of continuous overlapped speech

def find_file(base_name):
    """Bulletproof file finder: matches the name regardless of the extension."""
    if not os.path.exists(WORKING_DIR):
        return None
        
    for file in os.listdir(WORKING_DIR):
        # Split the file name from its extension
        name, ext = os.path.splitext(file)
        if name == base_name:
            return os.path.join(WORKING_DIR, file)
    return None

def create_advanced_sample(speech_files, noise_file, output_name):
    print(f"⏳ Generating {output_name}...")
    
    command = ["ffmpeg", "-y"]
    missing_files = []
    
    # 1. Check and add speech files (with infinite looping)
    for sf in speech_files:
        path = find_file(sf)
        if path is None:
            missing_files.append(sf)
        else:
            command.extend(["-stream_loop", "-1", "-i", path])
            
    # 2. Check and add noise file (with infinite looping)
    noise_path = find_file(noise_file)
    if noise_path is None:
        missing_files.append(noise_file)
    else:
        command.extend(["-stream_loop", "-1", "-i", noise_path])

    # Halt if any files are missing
    if missing_files:
        print(f"❌ ERROR: Cannot find the following files in {WORKING_DIR}:")
        for mf in missing_files:
            print(f"   - {mf} (Checked all extensions)")
        print("-" * 50)
        return

    # 3. Build the Complex Filter for 16kHz Mono Telephony
    filter_parts = []
    num_speech = len(speech_files)
    
    # Format speech tracks: Staggered delays for overlap, Telephony bandpass, Mono
    for i in range(num_speech):
        delay_ms = i * 4500  
        f = (f"[{i}:a]adelay={delay_ms}|{delay_ms},"
             f"highpass=f=300,lowpass=f=3400,"
             f"aformat=sample_rates=16000:channel_layouts=mono[s{i}];")
        filter_parts.append(f)

    # Format noise track: Lower volume (0.3), Mono, 16kHz
    noise_idx = num_speech
    f_noise = f"[{noise_idx}:a]volume=0.3,aformat=sample_rates=16000:channel_layouts=mono[n];"
    filter_parts.append(f_noise)

    # Mix everything together seamlessly into ONE channel (Mono)
    mix_inputs = "".join([f"[s{i}]" for i in range(num_speech)]) + "[n]"
    total_inputs = num_speech + 1
    f_mix = f"{mix_inputs}amix=inputs={total_inputs}:duration=longest:dropout_transition=2[out]"
    filter_parts.append(f_mix)

    filter_complex = "".join(filter_parts)

    # 4. Finalize command with duration limit and output path
    out_path = os.path.join(WORKING_DIR, f"{output_name}.wav")
    command.extend([
        "-filter_complex", filter_complex,
        "-map", "[out]",
        "-t", DURATION,
        "-ar", "16000", # Force 16kHz sample rate for output
        "-ac", "1",     # Force exactly 1 channel (Mono) to fix the panning issue
        out_path
    ])

    # 5. Execute
    try:
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        print(f"✅ Success: Saved {output_name}.wav (Duration: {DURATION}s)\n")
    except subprocess.CalledProcessError:
        print(f"❌ FAILED to generate {output_name}. Check FFmpeg installation.\n")

# --- EXECUTE TASKS ---
if __name__ == "__main__":
    print(f"Starting advanced batch processing in: {WORKING_DIR}\n")

    # Sample 1: 2 Speakers + Heavy Traffic
    create_advanced_sample(
        speech_files=["2 (1)", "2 (2)"], 
        noise_file="tanweraman-heavy-traffic-sound-stereo-10-min-279317",
        output_name="Deliverable_Sample_1_Final"
    )

    # Sample 2: 2 Speakers + Traffic Shor
    create_advanced_sample(
        speech_files=["2 (2)", "2 (3)"], 
        noise_file="Sound of traffic, A Traffic noise, Traffic Shor, Non Stop Traffic",
        output_name="Deliverable_Sample_2_Final"
    )

    # Sample 3: 3 Speakers (Max Overlap!) + Suburban Alley
    create_advanced_sample(
        speech_files=["2 (1)", "2 (2)", "2 (3)"], 
        noise_file="arunangshubanerjee-suburban-alley-traffic-ambience-359577 (1)",
        output_name="Deliverable_Sample_3_Final"
    )
    
    print("Processing complete! 🎧 Please listen to the output to verify the overlap and mono mix.")