"""
Cat Image Analyzer
==================
Checks if cat images are real or AI-generated,
searches Google Images for Instagram/Facebook matches,
and saves results to an Excel file.

Requirements: pip install requests openpyxl pillow serpapi
"""

import os
import glob
import base64
import requests
import openpyxl
import time
from pathlib import Path
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# ============================================================
# ✏️  EDIT THESE SETTINGS BEFORE RUNNING
# ============================================================
FOLDER_PATH    = r"D:\Cat\cat_15"          # Folder with cat images
SERP_API_KEY   = "YOUR_SERPAPI_KEY"        # From https://serpapi.com  (free: 100 searches/month)
ANTHROPIC_KEY  = "YOUR_ANTHROPIC_API_KEY"  # From https://console.anthropic.com
OUTPUT_FILE    = r"D:\Cat\cat_results.xlsx" # Where to save results
MAX_IMAGES     = 7                          # How many images to check (5-7 recommended)
# ============================================================


def get_image_files(folder_path: str, max_count: int = 7) -> list:
    """Grab up to max_count image files from the folder."""
    extensions = ["*.jpg", "*.jpeg", "*.png", "*.webp", "*.bmp"]
    images = []
    for ext in extensions:
        images.extend(glob.glob(os.path.join(folder_path, ext)))
        images.extend(glob.glob(os.path.join(folder_path, ext.upper())))
    seen = set()
    unique = []
    for img in images:
        norm = os.path.normcase(img)
        if norm not in seen:
            seen.add(norm)
            unique.append(img)
    return sorted(unique)[:max_count]


def encode_image_base64(image_path: str) -> tuple:
    """Return (base64_string, media_type) for an image file."""
    ext = Path(image_path).suffix.lower()
    media_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".bmp": "image/bmp",
    }
    media_type = media_map.get(ext, "image/jpeg")
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8"), media_type


def check_real_or_fake(image_path: str, api_key: str) -> str:
    """
    Use Claude Vision API to decide: REAL photo or AI-GENERATED.
    Returns a short verdict string.
    """
    b64, media_type = encode_image_base64(image_path)
    payload = {
        "model": "claude-opus-4-5",
        "max_tokens": 150,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": b64,
                        },
                    },
                    {
                        "type": "text",
                        "text": (
                            "Examine this image carefully. "
                            "Is it a REAL photograph of a cat, or is it AI-GENERATED / digitally faked? "
                            "Reply in this exact format:\n"
                            "VERDICT: [REAL or AI-GENERATED]\n"
                            "REASON: [one short sentence, max 20 words]"
                        ),
                    },
                ],
            }
        ],
    }
    resp = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json=payload,
        timeout=30,
    )
    if resp.status_code == 200:
        return resp.json()["content"][0]["text"].strip()
    return f"API Error {resp.status_code}: {resp.text[:100]}"


def reverse_image_search(image_path: str, serp_key: str) -> dict | None:
    """
    Upload image to SerpAPI Google Reverse Image Search.
    Returns raw JSON result or None on failure.
    """
    with open(image_path, "rb") as img_file:
        resp = requests.post(
            "https://serpapi.com/search",
            params={"engine": "google_reverse_image", "api_key": serp_key},
            files={"image_file": img_file},
            timeout=60,
        )
    if resp.status_code == 200:
        return resp.json()
    print(f"    ⚠ SerpAPI error {resp.status_code}: {resp.text[:120]}")
    return None


def extract_social_links(search_data: dict | None) -> tuple:
    """
    Parse SerpAPI result and collect Instagram / Facebook usernames.
    Returns (instagram_list, facebook_list).
    """
    insta, fb = [], []
    if not search_data:
        return insta, fb

    # Collect every link in the response
    all_links = []
    for section in ("inline_images", "image_results", "knowledge_graph", "organic_results"):
        for item in search_data.get(section, []):
            for key in ("link", "source", "thumbnail", "url"):
                val = item.get(key, "")
                if isinstance(val, str) and val:
                    all_links.append(val)

    def parse_username(url: str, domain: str) -> str | None:
        if domain not in url:
            return None
        after = url.split(domain)[1].lstrip("/")
        username = after.split("/")[0].split("?")[0]
        return username if username else None

    for link in all_links:
        ig = parse_username(link, "instagram.com")
        if ig and ig not in insta:
            insta.append(f"@{ig}")
        fbu = parse_username(link, "facebook.com")
        if fbu and fbu not in fb:
            fb.append(f"fb/{fbu}")

    return insta, fb


def build_excel(results: list, output_path: str) -> None:
    """Create a nicely formatted Excel file from the results list."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Cat Image Results"

    # --- Styles ---
    header_fill   = PatternFill("solid", fgColor="1A1A2E")
    header_font   = Font(bold=True, color="E94560", size=12, name="Calibri")
    cell_font     = Font(name="Calibri", size=11)
    alt_fill      = PatternFill("solid", fgColor="F5F5F5")
    center        = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left          = Alignment(horizontal="left",   vertical="center", wrap_text=True)
    thin_border   = Border(
        left=Side(style="thin", color="CCCCCC"),
        right=Side(style="thin", color="CCCCCC"),
        top=Side(style="thin", color="CCCCCC"),
        bottom=Side(style="thin", color="CCCCCC"),
    )

    # --- Header row ---
    headers = ["#", "File Name", "Instagram ID", "Facebook ID", "Real or AI-Generated", "Verdict"]
    widths  = [5, 25, 22, 22, 45, 12]
    for col_idx, (header, width) in enumerate(zip(headers, widths), start=1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.fill      = header_fill
        cell.font      = header_font
        cell.alignment = center
        cell.border    = thin_border
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    ws.row_dimensions[1].height = 30

    # --- Data rows ---
    for row_idx, item in enumerate(results, start=2):
        row_fill = PatternFill("solid", fgColor="FFFFFF") if row_idx % 2 == 0 else alt_fill

        verdict_text = "REAL" if "REAL" in item.get("verdict", "").upper() else "AI-GENERATED"
        verdict_color = "2ECC71" if verdict_text == "REAL" else "E74C3C"

        row_data = [
            row_idx - 1,
            item.get("filename", ""),
            item.get("instagram", "Not Found"),
            item.get("facebook", "Not Found"),
            item.get("verdict", ""),
            verdict_text,
        ]
        for col_idx, value in enumerate(row_data, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.fill      = row_fill
            cell.font      = Font(name="Calibri", size=11,
                                  bold=(col_idx == 6),
                                  color=(verdict_color if col_idx == 6 else "000000"))
            cell.alignment = center if col_idx in (1, 3, 4, 6) else left
            cell.border    = thin_border

        ws.row_dimensions[row_idx].height = 40

    # --- Freeze header ---
    ws.freeze_panes = "A2"

    wb.save(output_path)


# ============================================================
# MAIN
# ============================================================
def main():
    print("\n" + "=" * 55)
    print("  🐱  Cat Image Analyzer  🐱")
    print("=" * 55)

    # Validate config
    if SERP_API_KEY == "YOUR_SERPAPI_KEY" or ANTHROPIC_KEY == "YOUR_ANTHROPIC_API_KEY":
        print("\n❌  ERROR: Please open this script and fill in your API keys.")
        print("    SERP_API_KEY   → https://serpapi.com")
        print("    ANTHROPIC_KEY  → https://console.anthropic.com")
        return

    # Get images
    images = get_image_files(FOLDER_PATH, MAX_IMAGES)
    if not images:
        print(f"\n❌  No images found in: {FOLDER_PATH}")
        return

    print(f"\n📂  Folder : {FOLDER_PATH}")
    print(f"📸  Images : {len(images)} found\n")
    for img in images:
        print(f"     → {os.path.basename(img)}")
    print()

    results = []
    for i, image_path in enumerate(images, start=1):
        filename = os.path.basename(image_path)
        print(f"[{i}/{len(images)}] Processing: {filename}")

        # Step 1: Real vs Fake
        print("   🔍 Checking real vs AI-generated...")
        verdict = check_real_or_fake(image_path, ANTHROPIC_KEY)
        print(f"   → {verdict[:80]}")

        # Step 2: Reverse Image Search
        print("   🌐 Reverse image search on Google...")
        search_data = reverse_image_search(image_path, SERP_API_KEY)

        insta_list, fb_list = extract_social_links(search_data)
        print(f"   → Instagram : {insta_list or ['Not found']}")
        print(f"   → Facebook  : {fb_list or ['Not found']}")
        print()

        results.append({
            "filename":  filename,
            "instagram": ", ".join(insta_list) if insta_list else "Not Found",
            "facebook":  ", ".join(fb_list)    if fb_list    else "Not Found",
            "verdict":   verdict,
        })

        time.sleep(2)  # Be polite to APIs

    # Save Excel
    print(f"💾  Saving results to: {OUTPUT_FILE}")
    build_excel(results, OUTPUT_FILE)
    print(f"\n✅  Done! Open the Excel file at:\n    {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
