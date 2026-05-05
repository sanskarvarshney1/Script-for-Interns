import os
import csv

# ==========================================
# CHANGE THIS TO YOUR EXACT FOLDER
# ==========================================
LOCAL_FOLDER = r"D:\Cat\cat_15" 
CSV_FILENAME = r"D:\Cat\offline_results.csv"
# ==========================================

print("Gathering image files...")

with open(CSV_FILENAME, mode='w', newline='', encoding='utf-8') as file:
    writer = csv.writer(file)
    writer.writerow(["Image File Name", "Is it Real?", "Social Media ID & Proof Link"]) 

    count = 0
    # Look through the specific folder
    for filename in os.listdir(LOCAL_FOLDER):
        if filename.lower().endswith(('.png', '.jpg', '.jpeg')):
            # Write the file name, leaving the rest blank for you to fill
            writer.writerow([filename, "", ""])
            print(f"Added: {filename}")
            count += 1

print(f"\nSuccess! {count} images added to {CSV_FILENAME}")