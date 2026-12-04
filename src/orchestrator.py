# Runs the whole documentary pipeline: asks for a topic and doc name, uses Claude Code skills to write the
# narrative, real image suggestions and thumbnail prompt, then runs every script step for that doc name.
# TO RUN (from the documentary-content folder): python src/orchestrator.py
import json
import os
import subprocess
import sys
from dotenv import load_dotenv

# Put the terminal back to normal first: a stopped run can leave it in raw mode, where Enter shows up as ^M instead of submitting
subprocess.run(["stty", "sane"])

# Ask for the folder name first
doc_name = input("What is the doc name? ")

# Each project has its own folder in inputs/ with its own narrative.txt
doc_folder = "inputs/" + doc_name
narrative_path = doc_folder + "/narrative.txt"

# Only a new doc needs a topic, an existing doc folder already has its story
video_topic = ""
if os.path.exists(doc_folder):
    print("Found " + doc_folder + ", skipping the video topic question")
else:
    video_topic = input("What is the video topic? ")
    os.makedirs(doc_folder)

# Full path to the Claude Code CLI, since ~/.local/bin is not on the terminal's PATH
claude_cli_path = os.path.expanduser("~/.local/bin/claude")

# The claude CLI logs in with the token from .env, but it only reads it from a variable named CLAUDE_CODE_OAUTH_TOKEN
load_dotenv()
os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = os.environ["CLAUDE_SHORT_LIVED_TOKEN"]

# Tools Claude Code is allowed to use without asking, since it runs headless (no one to approve prompts)
claude_allowed_tools = "Read Write Edit Bash WebSearch WebFetch"

# Tells Claude it runs without a user, so the skills don't stop to ask questions
no_questions_note = " You are running non-interactively with no user to answer questions. Do not ask anything. The doc name is " + doc_name + ". Overwrite any existing output files without asking. We are inside the documentary-content folder, so the doc folder is " + doc_folder + "/."


# Builds the claude command that runs one skill prompt in headless (-p) mode
# Every claude call below gets stdin=subprocess.DEVNULL (no keyboard input) so it can't leave the terminal in raw mode
def build_claude_command(skill_prompt):
    return [claude_cli_path, "-p", skill_prompt + no_questions_note, "--allowedTools", claude_allowed_tools]


# Step 1: write the storyboard narrative and save it to narrative.txt
storyboard_prompt = "/documentary-storyboard Topic: " + video_topic + ". Save the numbered scenes (only the scenes, in the skill's scene format) to " + narrative_path + "."

# Skip the storyboard if narrative.txt already exists
if os.path.exists(narrative_path):
    print("Skipping /documentary-storyboard, " + narrative_path + " already exists")
else:
    print('==========================================')
    print("Running /documentary-storyboard")
    print('==========================================\n\n\n')
    # stdout=subprocess.DEVNULL hides Claude's printed reply, errors (stderr) still show
    subprocess.run(build_claude_command(storyboard_prompt), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, check=True)
    print("/documentary-storyboard finished")

# Step 2: run the real image suggester, the thumbnail prompt and the titles maker at the same time, all reading the new narrative.txt
real_images_prompt = "/real-image-suggester Read the narrative from " + narrative_path + "."
thumbnail_prompt = "/youtube-thumbnail-prompt Read the narrative from " + narrative_path + "."
titles_prompt = "/titles-json-maker Read the narrative from " + narrative_path + "."

# The output file each skill makes, used to skip skills that already ran
real_images_output_path = doc_folder + "/real_images_suggestions.md"
thumbnail_output_path = doc_folder + "/thumbnail-prompt.txt"
titles_output_path = doc_folder + "/titles.json"

# Start each skill only if its output doesn't exist yet, and keep the running ones (with their skill name) so we can wait on them
# stdout=subprocess.DEVNULL hides Claude's printed reply, errors (stderr) still show
running_skill_processes = []

if os.path.exists(real_images_output_path):
    print("Skipping /real-image-suggester, " + real_images_output_path + " already exists")
else:
    print("Running /real-image-suggester")
    running_skill_processes.append(("/real-image-suggester", subprocess.Popen(build_claude_command(real_images_prompt), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)))

if os.path.exists(thumbnail_output_path):
    print("Skipping /youtube-thumbnail-prompt, " + thumbnail_output_path + " already exists")
else:
    print("Running /youtube-thumbnail-prompt")
    running_skill_processes.append(("/youtube-thumbnail-prompt", subprocess.Popen(build_claude_command(thumbnail_prompt), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)))

if os.path.exists(titles_output_path):
    print("Skipping /titles-json-maker, " + titles_output_path + " already exists")
else:
    print("Running /titles-json-maker")
    running_skill_processes.append(("/titles-json-maker", subprocess.Popen(build_claude_command(titles_prompt), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)))

# Wait for the parallel skills to finish before moving on, and say when each one is done
for skill_name, skill_process in running_skill_processes:
    skill_process.wait()
    print(skill_name + " finished")

# Each step is a script in src/ that takes the doc name and the narrative path as arguments, run in order
steps = [
    # "image_generator.py",
    # "image_coords_extractor.py",  # needed by the parallax animator
    # "depth_map_generator.py",  # needed by the parallax animator
    # "narration_voice_generator.py",
    "animate_parallax.py",  # only makes the parallax scenes
    "animate_krea.py",  # only makes the video scenes
    "animate_blender.py",  # only makes the render scenes
    "final_video_generator.py",
]

# Each project lists which animator makes each scene in its own animation_scenes_type.json, like:
# {"parallax": ["scene_3", "scene_4"], "video": ["scene_1", "scene_5"], "render": ["scene_7", "scene_9"]}
# A brand new doc won't have one yet, so start it with three empty lists
animation_scenes_path = doc_folder + "/animation_scenes_type.json"
if not os.path.exists(animation_scenes_path):
    with open(animation_scenes_path, "w") as animation_scenes_file:
        json.dump({"parallax": [], "video": [], "render": []}, animation_scenes_file, indent=4)

with open(animation_scenes_path) as animation_scenes_file:
    animation_scenes = json.load(animation_scenes_file)

# Each animator gets only its own scene names as extra arguments
scenes_for_step = {"animate_parallax.py": animation_scenes["parallax"], "animate_krea.py": animation_scenes["video"], "animate_blender.py": animation_scenes["render"]}

# How many scenes have been picked across all three types
picked_scene_count = len(animation_scenes["parallax"]) + len(animation_scenes["video"]) + len(animation_scenes["render"])

try:
    for step in steps:
        # With no scenes picked yet, stop before the first animator so the user can fill in animation_scenes_type.json
        if step in scenes_for_step and picked_scene_count == 0:
            print(animation_scenes_path + " is empty so orchestrator was ended")
            sys.exit()

        print('==========================================')
        print("Running", step)
        print('==========================================\n\n\n')

        # Steps that are not animators get no extra arguments
        extra_arguments = scenes_for_step.get(step, [])
        subprocess.run([sys.executable, "src/" + step, doc_name, narrative_path] + extra_arguments, check=True)

    # Last step: write the YouTube description with the same doc name
    description_output_path = doc_folder + "/description.txt"
    if os.path.exists(description_output_path):
        print("Skipping /youtube-description-maker, " + description_output_path + " already exists")
    else:
        print('==========================================')
        print("Running /youtube-description-maker")
        print('==========================================\n\n\n')
        description_prompt = "/youtube-description-maker Read the narrative from " + narrative_path + "."
        # stdout=subprocess.DEVNULL hides Claude's printed reply, errors (stderr) still show
        subprocess.run(build_claude_command(description_prompt), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, check=True)
        print("/youtube-description-maker finished")
finally:
    # Runs even if a step crashes: kill every ffmpeg process so they don't pile up in memory
    subprocess.run(["pkill", "-9", "-i", "ffmpeg"])

    # Kill every python process, including other orchestrator runs (-i because macOS can name it "Python")
    # On macOS pkill skips its own parents, so this orchestrator survives and exits normally
    subprocess.run(["pkill", "-9", "-i", "python"])

print("Done! Final video is in videos/" + doc_name + "/final_video.mp4")



#the tidbit archive
