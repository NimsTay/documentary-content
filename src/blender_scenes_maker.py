# Makes one Blender script and one still picture for every "render" scene of a documentary, one scene at a time.
# For each scene listed under "render" in inputs/<doc_name>/animation_scenes_type.json:
#   1. reads the scene's Render prompt from inputs/<doc_name>/narrative.md
#   2. reads how long the scene's narration is in audio/<doc_name>/scene_N.*
#   3. asks a Claude session running the /blender-script-maker skill to write renders/<doc_name>/scene_N.py
#   4. runs that script once in Blender, which renders the middle frame as renders/<doc_name>/scene_N.jpg
# Scenes whose still (scene_N.jpg) already exists are skipped. Delete a still to remake that scene.
# Scenes that already have a script (scene_N.py) but no still keep their script and only get the still rendered.
# Workflow: run once to make the stills, check them, delete the ones you don't like, then run again.
# TO RUN (from the documentary-content folder): python src/blender_scenes_maker.py <doc_name>
# Add --orientation vertical for the 9:16 mobile version: its input and output files all end with "-mobile" (scene_1-mobile.png, narrative-mobile.md)
import glob
import json
import os
import re
import subprocess
import sys
from dotenv import load_dotenv
from orientation_settings import is_vertical, file_suffix, orientation_folder

# The doc name is passed in by the orchestrator
doc_name = sys.argv[1]

# Folders are found relative to this file so the script works from any directory
content_folder = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
project_root_folder = os.path.dirname(content_folder)
narrative_path = os.path.join(content_folder, "inputs", doc_name, orientation_folder, "narrative" + file_suffix + ".md")
animation_scenes_path = os.path.join(content_folder, "inputs", doc_name, orientation_folder, "animation_scenes_type" + file_suffix + ".json")
audio_folder = os.path.join(content_folder, "audio", doc_name, orientation_folder)
assets_folder = os.path.join(content_folder, "assets", doc_name, orientation_folder)
# Every Blender script and still made here goes in this folder, named scene_N.py and scene_N.jpg
renders_folder = os.path.join(content_folder, "renders", doc_name, orientation_folder)
os.makedirs(renders_folder, exist_ok=True)

# Full paths to Blender and the Claude Code CLI
blender_path = "/Applications/Blender.app/Contents/MacOS/Blender"
claude_cli_path = os.path.expanduser("~/.local/bin/claude")

# Tools Claude is allowed to use without asking, since it runs headless (no one to approve prompts)
claude_allowed_tools = "Read Write Edit Bash WebFetch"

# The claude CLI logs in with the token from .env, but it only reads it from a variable named CLAUDE_CODE_OAUTH_TOKEN
load_dotenv()
os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = os.environ["CLAUDE_SHORT_LIVED_TOKEN"]


def get_media_seconds(media_path):
    # Ask ffprobe (comes with ffmpeg) how long an audio file is
    ffprobe_output = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", media_path])
    return float(ffprobe_output)


def get_render_scene_numbers():
    # The "render" list can hold numbers (7) or names ("scene_7"), so turn both into numbers, in order
    with open(animation_scenes_path) as animation_scenes_file:
        animation_scenes = json.load(animation_scenes_file)
    return sorted(int(str(scene_entry).replace("scene_", "")) for scene_entry in animation_scenes["render"])


def get_render_prompts_by_scene_number():
    # Cut the narrative into scenes. The split gives [intro, "1", scene 1 text, "2", scene 2 text, ...]
    narrative_text = open(narrative_path).read()
    scene_pieces = re.split(r"^(?:#+ )?Scene #(\d+)", narrative_text, flags=re.MULTILINE)
    render_prompts_by_scene_number = {}
    for scene_number_text, scene_text in zip(scene_pieces[1::2], scene_pieces[2::2]):
        # The Render prompt is one line, written as "- Render prompt: ..." (quotes around it are removed)
        render_prompt_match = re.search(r"Render[ _]prompt:\s*(.*)", scene_text)
        if render_prompt_match:
            render_prompts_by_scene_number[int(scene_number_text)] = render_prompt_match.group(1).strip().strip('"')
    return render_prompts_by_scene_number


def make_skill_request(scene_name, scene_seconds, render_prompt):
    # The skill renders 1920x1080 unless it is told otherwise
    vertical_note = " Render vertical 9:16: set resolution_x to 1080 and resolution_y to 1920, and compose the scene tall." if is_vertical else ""
    # Everything the skill would ask for is given here, so it never stops to ask a question
    return f"/blender-script-maker docName: {doc_name}. Duration: {scene_seconds:.2f} seconds. Scene name: {scene_name}. Output folder: {renders_folder}. Assets folder: {assets_folder}. Scene prompt: {render_prompt}{vertical_note} You are running non-interactively with no user to answer questions. Do not ask anything, do not run Blender, and overwrite {renders_folder}/{scene_name}.py if it exists."


render_scene_numbers = get_render_scene_numbers()
render_prompts_by_scene_number = get_render_prompts_by_scene_number()
print("Blender scenes to make: " + str(render_scene_numbers))

for scene_position, scene_number in enumerate(render_scene_numbers, start=1):
    scene_name = "scene_" + str(scene_number) + file_suffix
    script_path = os.path.join(renders_folder, scene_name + ".py")
    still_path = os.path.join(renders_folder, scene_name + ".jpg")
    print("\n########## " + scene_name + " (" + str(scene_position) + " of " + str(len(render_scene_numbers)) + ") ##########", flush=True)

    # Skip scenes that already have their still, so only missing ones are made (delete a still to remake it)
    if os.path.exists(still_path):
        print("Skipping " + scene_name + ", " + still_path + " already exists")
        continue

    # Only ask Claude for a script when there is none yet. An existing script is reused as is.
    if os.path.exists(script_path):
        print(scene_name + " already has " + script_path + ", skipping the script writing and only rendering the still", flush=True)
    else:
        # Skip scenes with no Render prompt in the narrative
        if scene_number not in render_prompts_by_scene_number:
            print("Skipping " + scene_name + ", no Render prompt in " + narrative_path)
            continue

        # Skip scenes with no narration audio because there is nothing to match the length to
        audio_files = glob.glob(os.path.join(audio_folder, scene_name + ".*"))
        if not audio_files:
            print("Skipping " + scene_name + ", no audio in " + audio_folder)
            continue

        scene_seconds = get_media_seconds(audio_files[0])
        render_prompt = render_prompts_by_scene_number[scene_number]
        print(scene_name + " narration is " + str(round(scene_seconds, 2)) + " seconds")
        print("Render prompt: " + render_prompt, flush=True)

        # Claude writes the Blender script with the skill. It runs from the project root so the skill's folders (like forma_test/assets) are found.
        print("Writing " + script_path + " with /blender-script-maker", flush=True)
        subprocess.run([claude_cli_path, "-p", make_skill_request(scene_name, scene_seconds, render_prompt), "--allowedTools", claude_allowed_tools], stdin=subprocess.DEVNULL, cwd=project_root_folder)

    if not os.path.exists(script_path):
        print("Skipping " + scene_name + ", Claude did not save " + script_path)
        continue

    # Run the script once in Blender. With no extra arguments it renders only the middle frame as scene_N.jpg
    print("Rendering the still for " + scene_name + " with Blender", flush=True)
    subprocess.run([blender_path, "--background", "--python", script_path])

    if os.path.exists(still_path):
        print("Finished " + scene_name + ", still saved to " + still_path, flush=True)
    else:
        print(scene_name + " has a script but no still, check the Blender output above", flush=True)

print("\nDone! Blender scripts and stills are in " + renders_folder)
