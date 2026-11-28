# Runs the whole documentary pipeline: asks for a topic and doc name, uses Claude Code skills to write the
# narrative, real image suggestions and thumbnail prompt, then runs every script step for that doc name.
# TO RUN (from the documentary-content folder): python src/orchestrator.py
import glob
import json
import os
import subprocess
import sys
from dotenv import load_dotenv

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
    subprocess.run(build_claude_command(storyboard_prompt), check=True)

# Step 2: run the real image suggester, the thumbnail prompt and the titles maker at the same time, all reading the new narrative.txt
real_images_prompt = "/real-image-suggester Read the narrative from " + narrative_path + "."
thumbnail_prompt = "/youtube-thumbnail-prompt Read the narrative from " + narrative_path + "."
titles_prompt = "/titles-json-maker Read the narrative from " + narrative_path + "."

# The output file each skill makes, used to skip skills that already ran
real_images_output_path = doc_folder + "/real_images_suggestions.md"
thumbnail_output_path = doc_folder + "/thumbnail-prompt.txt"
titles_output_path = doc_folder + "/titles.json"

# Start each skill only if its output doesn't exist yet, and keep the running ones so we can wait on them
running_skill_processes = []

if os.path.exists(real_images_output_path):
    print("Skipping /real-image-suggester, " + real_images_output_path + " already exists")
else:
    print("Running /real-image-suggester")
    running_skill_processes.append(subprocess.Popen(build_claude_command(real_images_prompt)))

if os.path.exists(thumbnail_output_path):
    print("Skipping /youtube-thumbnail-prompt, " + thumbnail_output_path + " already exists")
else:
    print("Running /youtube-thumbnail-prompt")
    running_skill_processes.append(subprocess.Popen(build_claude_command(thumbnail_prompt)))

if os.path.exists(titles_output_path):
    print("Skipping /titles-json-maker, " + titles_output_path + " already exists")
else:
    print("Running /titles-json-maker")
    running_skill_processes.append(subprocess.Popen(build_claude_command(titles_prompt)))

# Wait for the parallel skills to finish before moving on
for skill_process in running_skill_processes:
    skill_process.wait()

# Each step is a script in src/ that takes the doc name and the narrative path as arguments, run in order
steps = [
    # "image_generator.py",
    # "image_coords_extractor.py",  # needed by the parallax animator
    # "depth_map_generator.py",  # needed by the parallax animator
    # "narration_voice_generator.py",
    "animate_parallax.py",  # only makes the scenes in parallax_scenes
    "animate_krea.py",  # makes every scene EXCEPT the ones in parallax_scenes
    "final_video_generator.py",
]

# Each project lists its parallax scene numbers in its own parallax_scenes.json, like [1, 4, 5, 7]
# A brand new doc won't have one yet, so start it as an empty list (no parallax scenes)
parallax_scenes_path = doc_folder + "/parallax_scenes.json"
if not os.path.exists(parallax_scenes_path):
    with open(parallax_scenes_path, "w") as parallax_scenes_file:
        json.dump([], parallax_scenes_file)

with open(parallax_scenes_path) as parallax_scenes_file:
    parallax_scene_numbers = json.load(parallax_scenes_file)

# The animators expect scene names like "scene_4", so turn each number into a name
parallax_scenes = ["scene_" + str(scene_number) for scene_number in parallax_scene_numbers]

# The two animators get the parallax scene list as extra arguments (the parallax one makes only those, the Krea one skips them)
steps_that_need_parallax_scenes = ["animate_parallax.py", "animate_krea.py"]

try:
    for step in steps:
        print('==========================================')
        print("Running", step)
        print('==========================================\n\n\n')

        extra_arguments = parallax_scenes if step in steps_that_need_parallax_scenes else []
        subprocess.run([sys.executable, "src/" + step, doc_name, narrative_path] + extra_arguments, check=True)

        # With no parallax scenes picked yet, stop after the narration so the user can fill in parallax_scenes.json
        if step == "narration_voice_generator.py" and len(parallax_scenes) == 0:
            print(parallax_scenes_path + " is empty so orchestrator was ended")
            sys.exit()

    # Last step: write the YouTube description with the same doc name
    description_output_path = doc_folder + "/description.txt"
    if os.path.exists(description_output_path):
        print("Skipping /youtube-description-maker, " + description_output_path + " already exists")
    else:
        print('==========================================')
        print("Running /youtube-description-maker")
        print('==========================================\n\n\n')
        description_prompt = "/youtube-description-maker Read the narrative from " + narrative_path + "."
        subprocess.run(build_claude_command(description_prompt), check=True)
finally:
    # Runs even if a step crashes: kill leftover ffmpeg rawvideo processes so they don't pile up in memory
    subprocess.run(["pkill", "-9", "-f", "ffmpeg -y -loglevel error -f rawvideo"])

    # Also kill any leftover python process running a script in src/, except the orchestrator files
    for script_path in glob.glob("src/*.py"):
        if "orchestrator" not in script_path:
            subprocess.run(["pkill", "-9", "-f", script_path])

print("Done! Final video is in videos/" + doc_name + "/final_video.mp4")



#the tidbit archive
