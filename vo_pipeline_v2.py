from PIL import Image
from pathlib import Path
from tqdm import tqdm
import pandas as pd

# =========================
# CONFIG
# =========================
ROOT_FOLDER = r"D:\JPEG Converter"
OUTPUT_EXCEL = "folder_image_count.xlsx"

IMAGE_CONVERT = [".png", ".webp", ".bmp", ".tiff", ".gif", ".heic", ".jfif"]
IMAGE_SKIP = [".jpg", ".jpeg"]

VIDEO_EXT = [".mp4", ".avi", ".mov", ".mkv", ".flv", ".wmv"]

# =========================
# IMAGE CONVERT FUNCTION
# =========================
def convert_image(path):
    try:
        ext = path.suffix.lower()

        if ext in IMAGE_SKIP:
            return "skip"

        if ext in IMAGE_CONVERT:
            img = Image.open(path)

            if img.mode in ("RGBA", "P"):
                img = img.convert("RGBA")
                bg = Image.new("RGB", img.size, (255, 255, 255))
                bg.paste(img, mask=img.split()[3] if img.mode == "RGBA" else None)
                img = bg
            else:
                img = img.convert("RGB")

            new_path = path.with_suffix(".jpg")
            img.save(new_path, "JPEG", quality=95)

            path.unlink()  # delete old file
            return "converted"

        return "ignore"

    except Exception as e:
        print(f"❌ Error: {path}")
        return "error"


# =========================
# MAIN PROCESS
# =========================
def main():
    root = Path(ROOT_FOLDER)

    all_files = list(root.rglob("*"))

    folder_counts = {}

    converted = skipped = deleted_video = 0

    print(f"🔍 Total files found: {len(all_files)}")

    for file in tqdm(all_files, desc="Processing"):

        if not file.is_file():
            continue

        ext = file.suffix.lower()

        # ❌ Delete videos
        if ext in VIDEO_EXT:
            try:
                file.unlink()
                deleted_video += 1
            except:
                pass
            continue

        # ✅ Convert images
        result = convert_image(file)

        if result == "converted":
            converted += 1
        elif result == "skip":
            skipped += 1

    # =========================
    # COUNT IMAGES PER FOLDER
    # =========================
    for folder in root.rglob("*"):
        if folder.is_dir():
            images = list(folder.glob("*.jpg")) + list(folder.glob("*.jpeg"))
            if images:
                folder_counts[folder.name] = len(images)

    # =========================
    # SAVE EXCEL
    # =========================
    df = pd.DataFrame([
        {"folder_name": k, "image_count": v}
        for k, v in folder_counts.items()
    ])

    df.to_excel(OUTPUT_EXCEL, index=False)

    # =========================
    # SUMMARY
    # =========================
    print("\n✅ DONE")
    print(f"Converted: {converted}")
    print(f"Skipped (already JPG): {skipped}")
    print(f"Videos deleted: {deleted_video}")
    print(f"Excel saved: {OUTPUT_EXCEL}")


if __name__ == "__main__":
    main()