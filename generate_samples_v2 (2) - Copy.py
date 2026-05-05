from PIL import Image
import os

# Your folder path
input_folder = r"D:\JPEG Converter"
output_folder = r"D:\JPEG Converter\output_images"

# Create output folder if not exists
if not os.path.exists(output_folder):
    os.makedirs(output_folder)

# Loop through files
for file in os.listdir(input_folder):
    file_path = os.path.join(input_folder, file)

    if file.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
        try:
            img = Image.open(file_path).convert("RGB")

            new_name = os.path.splitext(file)[0] + ".jpeg"
            output_path = os.path.join(output_folder, new_name)

            img.save(output_path, "JPEG")

            print(f"✅ Converted: {file} → {new_name}")

        except Exception as e:
            print(f"❌ Error: {file} → {e}")