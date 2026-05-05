import shutil
from pathlib import Path

# ==========================================
# CONFIGURATION
# ==========================================
# The specific directories from your screenshots
cat_dir = Path(r"D:\320 final data\CAT FINAL")
dog_dir = Path(r"D:\320 final data\Dog")

# Add them to a list so the script processes both
directories_to_scan = [cat_dir, dog_dir]

# The master output folder where all the final single images will go
output_folder = Path(r"D:\320 final data\output_single_images")
output_folder.mkdir(parents=True, exist_ok=True)

# Define what file types are considered images
image_exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tiff"}

print("Starting the in-depth image extraction...\n")

# Loop through both the CAT FINAL and Dog directories
for base_dir in directories_to_scan:
    if not base_dir.exists():
        print(f"⚠️ Directory not found: {base_dir}")
        continue
        
    print(f"\nScanning base directory: {base_dir.name}...")
    
    # Loop through all top-level folders (e.g., Cat_60, Dog_66)
    for top_folder in base_dir.iterdir():
        
        if top_folder.is_dir() and top_folder != output_folder:
            folder_name = top_folder.name
            image_found = False
            
            # .rglob('*') searches IN-DEPTH through all nested subfolders
            for file_path in top_folder.rglob('*'):
                
                # Check if the current item is an image file
                if file_path.is_file() and file_path.suffix.lower() in image_exts:
                    
                    # We found our first image! 
                    ext = file_path.suffix.lower()
                    new_filename = f"{folder_name}{ext}"  # e.g., Cat_60.jpg
                    new_filepath = output_folder / new_filename
                    
                    # Copy the image to the output folder
                    shutil.copy2(str(file_path), str(new_filepath))
                    
                    print(f"  -> Copied 1 image from '{folder_name}' -> Saved as '{new_filename}'")
                    
                    image_found = True
                    
                    # BREAK the loop so we only take exactly ONE image from this folder
                    break 
                    
            if not image_found:
                print(f"  ⚠️ Skipped '{folder_name}' - No images found anywhere inside.")

print(f"\n✅ Task Complete! All selected images are safely copied to: {output_folder}")