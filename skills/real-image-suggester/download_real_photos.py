# Downloads every Wikimedia Commons photo linked in a doc's real_images_suggestions.md
# Usage: python3 download_real_photos.py <docName>
# Add --orientation vertical for the mobile version: it reads vertical/real_images_suggestions-mobile.md and saves scene_N_1-mobile.jpg
# Saves to documentary-content/images/<docName>/<horizontal or vertical>/real_photos/scene_N_1.jpg, scene_N_2.jpg, scene_N_3.jpg

import hashlib
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

CONTENT_FOLDER = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content"

doc_name = sys.argv[1]
# Vertical (mobile) files have -mobile at the end of their names
file_suffix = "-mobile" if "vertical" in sys.argv[2:] else ""
# Every docName folder has a horizontal and a vertical subfolder
orientation_folder = "vertical" if "vertical" in sys.argv[2:] else "horizontal"
suggestions_md_path = os.path.join(CONTENT_FOLDER, "inputs", doc_name, orientation_folder, "real_images_suggestions" + file_suffix + ".md")
real_photos_folder = os.path.join(CONTENT_FOLDER, "images", doc_name, orientation_folder, "real_photos")
os.makedirs(real_photos_folder, exist_ok=True)

# How many times to try each photo, and how long to pause between photos so Wikimedia does not block us
MAX_DOWNLOAD_ATTEMPTS = 8
SECONDS_BETWEEN_DOWNLOADS = 3

# Photos that still failed after every attempt, shown at the end
failed_photos = []


def build_download_url(commons_file_name):
    # Commons stores files at /<first md5 char>/<first two md5 chars>/<file name>
    md5_of_name = hashlib.md5(commons_file_name.encode("utf-8")).hexdigest()
    quoted_file_name = urllib.parse.quote(commons_file_name)
    return f"https://upload.wikimedia.org/wikipedia/commons/{md5_of_name[0]}/{md5_of_name[:2]}/{quoted_file_name}?download"


def download_file(download_url, save_path):
    # Wikimedia blocks requests without a User-Agent
    request = urllib.request.Request(download_url, headers={"User-Agent": "documentary-image-downloader/1.0"})

    # Wikimedia often answers "429 Too Many Requests", so try again with a longer wait each time
    for attempt_number in range(1, MAX_DOWNLOAD_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                photo_bytes = response.read()
            with open(save_path, "wb") as output_file:
                output_file.write(photo_bytes)
            return True
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as download_error:
            # Use the wait time Wikimedia asks for if it sends one, otherwise wait longer each attempt
            wait_seconds = 15 * attempt_number
            if isinstance(download_error, urllib.error.HTTPError) and download_error.headers.get("Retry-After", "").isdigit():
                wait_seconds = int(download_error.headers["Retry-After"]) + 5
            print(f"  attempt {attempt_number} failed ({download_error}), waiting {wait_seconds} seconds")
            time.sleep(wait_seconds)

    return False


md_text = open(suggestions_md_path, encoding="utf-8").read()

# Split the md into pieces at each "scene N": key -> ["before", "3", "scene 3 text", "4", "scene 4 text", ...]
scene_pieces = re.split(r'"scene (\d+)"\s*:', md_text, flags=re.IGNORECASE)

for piece_index in range(1, len(scene_pieces), 2):
    scene_number = scene_pieces[piece_index]
    scene_text = scene_pieces[piece_index + 1]

    # Find every commons photo link in this scene, keeping order and skipping repeats
    photo_file_names = []
    for linked_name in re.findall(r'commons\.wikimedia\.org/wiki/File:([^"\'\s<>\\]+)', scene_text):
        clean_file_name = urllib.parse.unquote(linked_name).replace(" ", "_")
        if clean_file_name not in photo_file_names:
            photo_file_names.append(clean_file_name)

    # Max 3 photos per scene
    for photo_number, commons_file_name in enumerate(photo_file_names[:3], start=1):
        download_url = build_download_url(commons_file_name)
        jpg_save_path = os.path.join(real_photos_folder, f"scene_{scene_number}_{photo_number}{file_suffix}.jpg")
        # Skip photos downloaded on an earlier run, so a rerun only gets the missing ones
        if os.path.exists(jpg_save_path):
            print(f"scene {scene_number} photo {photo_number}: already saved, skipping")
            continue

        print(f"scene {scene_number} photo {photo_number}: {download_url}")
        time.sleep(SECONDS_BETWEEN_DOWNLOADS)

        if commons_file_name.lower().endswith((".jpg", ".jpeg")):
            download_worked = download_file(download_url, jpg_save_path)
        else:
            # Download with its real extension, then convert to jpg with macOS sips
            original_extension = os.path.splitext(commons_file_name)[1]
            temp_save_path = os.path.join(real_photos_folder, f"scene_{scene_number}_{photo_number}{file_suffix}{original_extension}")
            download_worked = download_file(download_url, temp_save_path)
            if download_worked:
                subprocess.run(["sips", "-s", "format", "jpeg", temp_save_path, "--out", jpg_save_path], capture_output=True)
                os.remove(temp_save_path)

        if not download_worked:
            failed_photos.append(f"scene {scene_number} photo {photo_number}: {commons_file_name}")

print(f"Done. Photos saved in {real_photos_folder}")
if failed_photos:
    print("These photos failed after every attempt. Run the script again to retry only these:")
    for failed_photo in failed_photos:
        print("  " + failed_photo)
