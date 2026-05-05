from PIL import Image
import os

input_dir = r"D:\Images"
output_dir = r"D:\Enhanced"

os.makedirs(output_dir, exist_ok=True)

for file in os.listdir(input_dir):
    if file.lower().endswith((".jpg", ".jpeg", ".png")):
        path = os.path.join(input_dir, file)

        img = Image.open(path)
        width, height = img.size

        if width < 800:
            print("Enhancing:", file)

            new_width = 1200
            new_height = int((height / width) * new_width)

            img = img.resize((new_width, new_height), Image.LANCZOS)
            img.save(os.path.join(output_dir, file), quality=95)
        else:
            print("Skipping:", file)

print("Done!")
