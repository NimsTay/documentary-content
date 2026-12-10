# Sketchfab downloader: searches for downloadable models with a CC0 or Standard license, lists them,
# and downloads the ones you pick as glTF into the assets/sketchfab folder
#
# Setup (once): get your API token on sketchfab.com under Settings > Password & API
# and put it in documentary_app/.env as a line: SKETCHFAB_TOKEN=your token here
# Run: python3 sketchfab_download.py "1960s sedan"

import sys
import os
import json
import zipfile
import urllib.request
import urllib.parse
from dotenv import load_dotenv

# license names used by the Sketchfab API: cc0 is Creative Commons Zero, st is the Sketchfab Standard license
allowed_license_slugs = ["cc0", "st"]
results_per_license = 12

assets_folder = "/Users/nimstay/Desktop/DEV/documentary_app/forma_test/assets/sketchfab"

# the token is read from the SKETCHFAB_TOKEN line in the project's .env file
load_dotenv("/Users/nimstay/Desktop/DEV/documentary_app/.env")
api_token = os.environ["SKETCHFAB_TOKEN"]

def fetch_json(url, use_token):
    headers = {"User-Agent": "forma-blender-test-script"}
    if use_token:
        headers["Authorization"] = "Token " + api_token
    request = urllib.request.Request(url, headers=headers)
    return json.loads(urllib.request.urlopen(request).read())

def search_models(search_term, license_slug):
    # only downloadable models with the given license, most liked first
    query = urllib.parse.urlencode({"type": "models", "q": search_term, "downloadable": "true", "license": license_slug, "sort_by": "-likeCount", "count": results_per_license})
    return fetch_json("https://api.sketchfab.com/v3/search?" + query, False)["results"]

def make_safe_folder_name(model_name):
    return "".join(character if character.isalnum() else "_" for character in model_name.lower())[:40]

def download_model(model, license_slug):
    # asks Sketchfab for a temporary download link, downloads the glTF zip and unzips it
    download_info = fetch_json("https://api.sketchfab.com/v3/models/" + model["uid"] + "/download", True)
    zip_url = download_info["gltf"]["url"]

    model_folder = assets_folder + "/" + make_safe_folder_name(model["name"])
    os.makedirs(model_folder, exist_ok=True)
    zip_path = model_folder + "/model.zip"
    # the temporary link needs no token header
    urllib.request.urlretrieve(zip_url, zip_path)
    zipfile.ZipFile(zip_path).extractall(model_folder)
    os.remove(zip_path)

    # keep the credit information next to the model (needed for some licenses, nice to have for all)
    credit_text = model["name"] + " by " + model["user"]["displayName"] + "\nLicense: " + license_slug + "\n" + model["viewerUrl"] + "\n"
    open(model_folder + "/credit.txt", "w").write(credit_text)
    print("Downloaded to " + model_folder)

# ---------- search ----------

search_term = sys.argv[1]
found_models = []
for license_slug in allowed_license_slugs:
    for model in search_models(search_term, license_slug):
        found_models.append((model, license_slug))

# ---------- show the results and let you pick ----------

for model_number, (model, license_slug) in enumerate(found_models, start=1):
    print(str(model_number) + ". " + model["name"] + " | by " + model["user"]["displayName"] + " | license: " + license_slug + " | faces: " + str(model.get("faceCount")) + " | " + model["viewerUrl"])

picked_numbers_text = input("Numbers to download, separated by commas (empty to quit): ")
if picked_numbers_text.strip() == "":
    sys.exit()

for picked_number in picked_numbers_text.split(","):
    picked_model, picked_license_slug = found_models[int(picked_number) - 1]
    download_model(picked_model, picked_license_slug)
