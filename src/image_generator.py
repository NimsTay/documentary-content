# Makes one Krea Seedream 5.5 image per scene in the narrative file and saves them in images/
# TO RUN (from the documentary-content folder): python src/image_generator.py <doc_name> <narrative_path>
# Add --orientation vertical for the 9:16 mobile version: its input and output files all end with "-mobile" (scene_1-mobile.png, narrative-mobile.md)
import os
import re
import sys
import time
import requests
from dotenv import load_dotenv
from orientation_settings import is_vertical, file_suffix, orientation_folder

load_dotenv()
krea_api_key = os.environ["KREA_KEY"]

generate_url = "https://api.krea.ai/generate/image/bytedance/seedream-5-5"
jobs_url = "https://api.krea.ai/jobs/"
auth_headers = {"Authorization": f"Bearer {krea_api_key}"}

# Folders are found relative to this file so the script works from any directory
project_folder = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The doc name is passed in as the first argument, the narrative file path as the second
doc_name = sys.argv[1]
narrative_path = sys.argv[2]
images_folder = os.path.join(project_folder, "images", doc_name, orientation_folder)
os.makedirs(images_folder, exist_ok=True)

# 1440p image size (Seedream 5.5 allows about 4.2 million pixels at most), turned on its side for vertical videos
image_width, image_height = (1440, 2560) if is_vertical else (2560, 1440)

# Style text sent to Krea for vertical images, the scene's visual prompt goes between the start and the end
vertical_style_start = """illustration in an original mid-century modern style with a subtle Bauhaus sense of balance: smooth, elegant, flowing shapes, graceful curved silhouettes, soft airbrushed gradients, fine grain, matte gouache finish. Refined and airy, like a 1950s travel poster or a vintage airline advertisment background. Characters are drawn as cohesive, natural figures with fluid anatomy and simplified detail. Geometry appears mainly in the sun, architecture and composition.

Pastel palette: dusty pink, peach, butter yellow, burnt orange, fuschia, mcm colors, powder blue, sage mint, soft lavender, warm cream, with soft plum for silhouettes. add your own picked contrasty colors as well

scene: """
vertical_style_end = """

No stacked or blocky shapes, no hard-edged cutouts, no rough textures, no heavy outlines, no comic book style, no photorealism, no 3D, no visible faces, no text, no letters, no logos, no wires or ropes, no crowds. rich contrast with halftone dot patterns and ink blots and cross hatching. deep rich contrasty colors. make visually appealing. use vintage aircraft and airline posters as refernce
"""

# Split the storyboard into one block of text per scene
storyboard_text = open(narrative_path).read()
scene_blocks = re.split(r"(?mi)^(?:#+ )?scene #", storyboard_text)[1:]  # case insensitive, and the optional "## " header works for "## Scene #1" and "Scene #1"


# Generates an image with the Krea Seedream model from the scene text, returns the image bytes (or None)
def generate_krea_image(scene_block):
    # Pull only the script and visual prompt lines, so the direction and render prompt are not sent to Krea
    # The "* " bullet is optional because pasted storyboards sometimes lose it
    script_text = re.search(r"(?mi)^(?:[*-] )?script: (.+)", scene_block).group(1)
    image_prompt_text = re.search(r"(?mi)^(?:[*-] )?visual prompt: (.+)", scene_block).group(1)
    # Horizontal keeps the original prompt format
    prompt = "Script: " + script_text + "\nVisual prompt: " + image_prompt_text + "\n"

    # Vertical uses the mid-century modern airline poster style, with the visual prompt as the scene
    if is_vertical:
        prompt = vertical_style_start + image_prompt_text + vertical_style_end

    request_body = {
        "prompt": prompt,
        "width": image_width,
        "height": image_height,
    }

    job_id = requests.post(generate_url, headers=auth_headers, json=request_body).json()["job_id"]

    # Check the job every few seconds until it is finished
    while True:
        job = requests.get(jobs_url + job_id, headers=auth_headers).json()
        if job["status"] in ["completed", "failed", "cancelled"]:
            break
        time.sleep(3)

    if job["status"] != "completed":
        return None

    return requests.get(job["result"]["urls"][0]).content


# Searches Wikimedia Commons (free stock images, no key needed) using the scene's script text, returns the image bytes (or None)
def find_stock_image(scene_block):
    # The search text is the story description from the "- Script:" line (an old "* Script:" line also works)
    script_text = re.search(r"(?mi)^(?:[*-] )?script: (.+)", scene_block).group(1).strip()

    # Commons finds nothing for a whole paragraph, so search with the names in it (capitalized words like Ferdinand, Zeppelin)
    # Words that start a sentence are skipped because they are capitalized for no reason
    sentences = re.split(r"[.?!]\s+", script_text)
    names = []
    for sentence in sentences:
        for word in sentence.split()[1:]:
            word = word.strip(",.?!\"'")
            if word[:1].isupper() and word not in names:
                names.append(word)
    search_text = " ".join(names[:4])

    search_params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": 6,  # 6 means files (images) on Commons
        "gsrsearch": search_text,
        "gsrlimit": 1,
        "prop": "imageinfo",
        "iiprop": "url",
        "iiurlwidth": 1280,  # ask for a 1280px wide thumbnail, Wikimedia blocks downloading huge originals
    }
    commons_headers = {"User-Agent": "documentary-image-script"}
    search_result = requests.get("https://commons.wikimedia.org/w/api.php", params=search_params, headers=commons_headers).json()

    if "query" not in search_result:
        return None

    first_page = list(search_result["query"]["pages"].values())[0]
    image_url = first_page["imageinfo"][0]["thumburl"]
    image_response = requests.get(image_url, headers=commons_headers)

    # Wikimedia answers 429 when we go too fast, so wait a bit and try again
    while image_response.status_code == 429:
        print("rate limited, waiting 30 seconds")
        time.sleep(30)
        image_response = requests.get(image_url, headers=commons_headers)

    image_response.raise_for_status()  # stops us from saving an error page as an image
    return image_response.content


for scene_block in scene_blocks:
    # The scene number is the first thing on the first line, e.g. "1" from "1" or "1: Title"
    scene_number = re.match(r"\d+", scene_block).group()

    # Skip scenes whose image was already made
    image_path = os.path.join(images_folder, f"scene_{scene_number}{file_suffix}.png")
    if os.path.exists(image_path):
        print(f"skipping scene {scene_number}, image already exists")
        continue

    print(f"starting scene {scene_number}")
    image_bytes = generate_krea_image(scene_block)

    if image_bytes is None:
        print(f"image failed for scene {scene_number}")
        continue

    open(image_path, "wb").write(image_bytes)
    print(f"saved {image_path}")
