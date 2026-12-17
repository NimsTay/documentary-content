# Makes one Three.js animation (a single HTML file) for every scene picked as "threejs" in inputs/<doc_name>/animation_scenes_type.json,
# using the scene's "Threejs-prompt:" in inputs/<doc_name>/narrative.md.
# Run narration_voice_generator.py first: each animation is made exactly as long as the scene's narration in audio/<doc_name>/scene_N.*
# For each scene it starts a new headless Claude session that runs the /threejs-animation-maker skill.
# Vertical videos run the /threejs-graphic-maker skill instead, which also gets the scene image (images/<doc_name>/vertical/scene_N-mobile.*) to match.
# The files are saved as threejs_animations/<doc_name>/scene_N.html.
# Scenes whose HTML already exists are skipped. Delete an HTML file to remake it.
# threejs_scene_renderer.py runs this script and then turns the animations into narrated video clips.
# TO RUN (from the documentary-content folder): python src/threejs_html_maker.py <doc_name>
# Add --orientation vertical for the 9:16 mobile version: its input and output files all end with "-mobile" (scene_1-mobile.html, narrative-mobile.md)
import glob
import json
import os
import re
import subprocess
import sys
from dotenv import load_dotenv
from orientation_settings import is_vertical, file_suffix, screen_ratio, orientation_folder

# The doc name is passed in by the orchestrator
doc_name = sys.argv[1]

# Folders are found relative to this file so the script works from any directory
content_folder = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
narrative_path = os.path.join(content_folder, "inputs", doc_name, orientation_folder, "narrative" + file_suffix + ".md")
animation_scenes_path = os.path.join(content_folder, "inputs", doc_name, orientation_folder, "animation_scenes_type" + file_suffix + ".json")
audio_folder = os.path.join(content_folder, "audio", doc_name, orientation_folder)
images_folder = os.path.join(content_folder, "images", doc_name, orientation_folder)
html_folder = os.path.join(content_folder, "threejs_animations", doc_name, orientation_folder)
os.makedirs(html_folder, exist_ok=True)

# Full path to the Claude Code CLI, since ~/.local/bin is not on the terminal's PATH
claude_cli_path = os.path.expanduser("~/.local/bin/claude")

# The claude CLI logs in with the session token from .env, but it only reads it from a variable named CLAUDE_CODE_OAUTH_TOKEN
load_dotenv()
os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = os.environ["CLAUDE_SHORT_LIVED_TOKEN"]

# Tools Claude Code is allowed to use without asking, since it runs headless (no one to approve prompts)
claude_allowed_tools = "Read Write Edit Bash WebSearch WebFetch"


def get_media_seconds(media_path):
    # Ask ffprobe (comes with ffmpeg) how long an audio file is
    ffprobe_output = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", media_path])
    return float(ffprobe_output)


def get_threejs_prompts(narrative_path):
    # Go through narrative.md and return {scene_number: threejs_prompt} for every scene that has a "Threejs-prompt:" that is not null
    # The line can be written as "- Threejs-prompt: ...", "* Threejs-prompt: ..." or "Threejs-prompt: ..."
    threejs_prompts = {}
    current_scene_number = None
    with open(narrative_path) as narrative_file:
        for line in narrative_file:
            line_without_bullet = line.strip().lstrip("#*- ").strip()
            scene_header_match = re.match(r"scene #(\d+)$", line_without_bullet.lower())
            if scene_header_match:
                current_scene_number = int(scene_header_match.group(1))
            elif current_scene_number is not None and line_without_bullet.lower().startswith("threejs-prompt:"):
                prompt_text = line_without_bullet.split(":", 1)[1].strip()
                if prompt_text.lower() not in ["", "null", "none"]:
                    threejs_prompts[current_scene_number] = prompt_text
    return threejs_prompts


def make_html_with_claude(threejs_prompt, audio_seconds, scene_image_path, html_path):
    # Starts a new headless Claude session that runs a Three.js skill with all of its inputs
    duration_text = str(round(audio_seconds, 2)) + " seconds."
    if is_vertical:
        skill_prompt = ("/threejs-graphic-maker Scene prompt: " + threejs_prompt
                        + " Orientation: vertical. Duration: " + duration_text
                        + " Scene image: " + scene_image_path)
    else:
        skill_prompt = ("/threejs-animation-maker Animation prompt: " + threejs_prompt
                        + " Screen ratio: a " + screen_ratio + " video. Duration: " + duration_text)
    skill_prompt += (" You are running non-interactively with no user to answer questions. Do not ask anything, all the inputs are given."
                     + " Save the single HTML file to exactly this path, overwriting it if it exists: " + html_path
                     + " Do not publish an artifact and do not open or run the HTML.")
    subprocess.run([claude_cli_path, "-p", skill_prompt, "--allowedTools", claude_allowed_tools], stdin=subprocess.DEVNULL, check=True)


threejs_prompts = get_threejs_prompts(narrative_path)
# Only keep the scenes picked as threejs, the list can hold numbers (7) or names ("scene_7")
with open(animation_scenes_path) as animation_scenes_file:
    animation_scenes = json.load(animation_scenes_file)
picked_scene_numbers = [int(str(scene_entry).replace("scene_", "")) for scene_entry in animation_scenes["threejs"]]
threejs_prompts = {scene_number: prompt for scene_number, prompt in threejs_prompts.items() if scene_number in picked_scene_numbers}

print("Three.js animations to make: " + str(list(threejs_prompts)))

for scene_position, scene_number in enumerate(threejs_prompts, start=1):
    scene_name = "scene_" + str(scene_number) + file_suffix
    html_path = os.path.join(html_folder, scene_name + ".html")
    # Claude writes the file under this name first, so a half written animation is not mistaken for a done one
    unfinished_html_path = os.path.join(html_folder, scene_name + "_unfinished.html")
    print("\n########## " + scene_name + " (" + str(scene_position) + " of " + str(len(threejs_prompts)) + ") ##########", flush=True)

    if os.path.exists(html_path):
        print("Skipping " + scene_name + ", " + html_path + " already exists")
        continue

    # Skip scenes with no narration audio because there is nothing to match the length to
    audio_files = glob.glob(os.path.join(audio_folder, scene_name + ".*"))
    if not audio_files:
        print("Skipping " + scene_name + ", no audio in " + audio_folder + " (run narration_voice_generator.py first)")
        continue
    audio_seconds = get_media_seconds(audio_files[0])

    # The scene image for the vertical skill to match, "none" if it has not been made
    image_files = glob.glob(os.path.join(images_folder, scene_name + ".*"))
    scene_image_path = image_files[0] if image_files else "none"

    skill_name = "/threejs-graphic-maker" if is_vertical else "/threejs-animation-maker"
    print("Making the HTML with " + skill_name + ", " + str(round(audio_seconds, 2)) + " seconds long", flush=True)
    make_html_with_claude(threejs_prompts[scene_number], audio_seconds, scene_image_path, unfinished_html_path)
    os.rename(unfinished_html_path, html_path)
    print("Saved " + html_path, flush=True)

print("\nDone! Three.js animations saved in " + html_folder)
