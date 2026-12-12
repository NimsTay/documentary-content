# Runs the whole documentary pipeline: asks for a topic and doc name, uses Claude Code skills to write the
# narrative, real image suggestions and thumbnail prompt, then runs every script step for that doc name.
# Order: storyboard -> 4 skills in parallel -> images -> narration audio -> Three.js animations (HTML) -> image coords -> Three.js clips (Blender steps are commented out)
#        -> Krea videos -> parallax videos -> final video -> YouTube description
# It also asks if the video is horizontal (16:9, about 10 minutes) or vertical (9:16 for phones, about 3 minutes).
# Vertical uses the same folders, but every input and output file name ends with "-mobile" (narrative-mobile.md, scene_1-mobile.png)
# TO RUN (from the documentary-content folder): python src/orchestrator.py
import glob
import json
import os
import subprocess
import sys
from dotenv import load_dotenv

# Put the terminal back to normal first: a stopped run can leave it in raw mode, where Enter shows up as ^M instead of submitting
subprocess.run(["stty", "sane"])

# Ask for the folder name first
doc_name = input("What is the doc name? ")

# Then ask for the shape of the video. Pressing Enter keeps the normal horizontal video
orientation_answer = input("Horizontal or vertical video? (h/v, Enter for horizontal) ")
is_vertical = orientation_answer.strip().lower().startswith("v")
orientation = "vertical" if is_vertical else "horizontal"
# Every file name of the vertical version ends with -mobile
file_suffix = "-mobile" if is_vertical else ""
# Added to every script call below
orientation_arguments = ["--orientation", orientation]

# Each project has its own folder in inputs/ with its own narrative.md
doc_folder = "inputs/" + doc_name
narrative_path = doc_folder + "/narrative" + file_suffix + ".md"

# Only a new doc needs a topic, an existing doc folder already has its story
# The vertical version has its own story, so it needs a topic until narrative-mobile.md exists
video_topic = ""
story_exists = os.path.exists(narrative_path) if is_vertical else os.path.exists(doc_folder)
if story_exists:
    print("Found " + doc_folder + ", skipping the video topic question")
else:
    video_topic = input("What is the video topic? ")
    os.makedirs(doc_folder, exist_ok=True)

# Full path to the Claude Code CLI, since ~/.local/bin is not on the terminal's PATH
claude_cli_path = os.path.expanduser("~/.local/bin/claude")

# The claude CLI logs in with the token from .env, but it only reads it from a variable named CLAUDE_CODE_OAUTH_TOKEN
load_dotenv()
os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = os.environ["CLAUDE_SHORT_LIVED_TOKEN"]

# Tools Claude Code is allowed to use without asking, since it runs headless (no one to approve prompts)
claude_allowed_tools = "Read Write Edit Bash WebSearch WebFetch"

# Tells Claude it runs without a user, so the skills don't stop to ask questions
no_questions_note = " You are running non-interactively with no user to answer questions. Do not ask anything. The doc name is " + doc_name + ". Overwrite any existing output files without asking. We are inside the documentary-content folder, so the doc folder is " + doc_folder + "/."

# The skills always use the normal file names, so for a vertical video tell them to use the -mobile ones
if is_vertical:
    no_questions_note += " This is the vertical 9:16 mobile version of the video. Every file you read or write in the doc folder has -mobile at the end of its name, for example titles-mobile.json instead of titles.json. Never create or change a file without -mobile, those belong to the horizontal version."


# Builds the claude command that runs one skill prompt in headless (-p) mode
# Every claude call below gets stdin=subprocess.DEVNULL (no keyboard input) so it can't leave the terminal in raw mode
def build_claude_command(skill_prompt):
    return [claude_cli_path, "-p", skill_prompt + no_questions_note, "--allowedTools", claude_allowed_tools]


# Prints a big header so each step is easy to spot in the terminal
def print_step_header(step_name):
    print('==========================================')
    print("Running " + step_name)
    print('==========================================\n\n\n', flush=True)


# Step 1: write the storyboard narrative and save it to narrative.md
# The vertical storyboard has its own skill. The title cards add about 25 seconds, so the narration is a bit under 3 minutes
storyboard_skill_name = "/documentary-storyboard-vertical" if is_vertical else "/documentary-storyboard"
storyboard_prompt = storyboard_skill_name + " Topic: " + video_topic + ". Save the numbered scenes (only the scenes, in the skill's scene format) to " + narrative_path + "."
if is_vertical:
    storyboard_prompt += " Write about 380 words of script in total, because title cards are added later and the finished video should be about 3 minutes."

# Skip the storyboard if narrative.md already exists
if os.path.exists(narrative_path):
    print("Skipping " + storyboard_skill_name + ", " + narrative_path + " already exists")
else:
    print_step_header(storyboard_skill_name)
    # Claude's printed reply goes to the terminal, so the output shows here
    subprocess.run(build_claude_command(storyboard_prompt), stdin=subprocess.DEVNULL, check=True)
    print(storyboard_skill_name + " finished")

# Step 2: run the real image suggester, the thumbnail prompt, the titles maker and the model suggester at the same time, all reading the new narrative.md
real_images_prompt = "/real-image-suggester Read the narrative from " + narrative_path + "."
thumbnail_prompt = "/youtube-thumbnail-prompt Read the narrative from " + narrative_path + "."
titles_prompt = "/titles-json-maker Read the narrative from " + narrative_path + "."
model_suggestions_prompt = "/model_lookup_suggester Read the narrative from " + narrative_path + "."

# What changes in these skills for a vertical video
if is_vertical:
    thumbnail_prompt += " Make the thumbnail vertical 9:16, 1080x1920, instead of 16:9."
    titles_prompt += " Make only 3 or 4 sections, because this video is about 3 minutes long."

# The output file each skill makes, used to skip skills that already ran
real_images_output_path = doc_folder + "/real_images_suggestions" + file_suffix + ".md"
thumbnail_output_path = doc_folder + "/thumbnail-prompt" + file_suffix + ".md"
titles_output_path = doc_folder + "/titles" + file_suffix + ".json"
model_suggestions_output_path = doc_folder + "/model_suggestions" + file_suffix + ".md"

# Start each skill only if its output doesn't exist yet, and keep the running ones (with their skill name) so we can wait on them
# Claude's printed reply goes to the terminal, so the output shows here
running_skill_processes = []

if os.path.exists(real_images_output_path):
    print("Skipping /real-image-suggester, " + real_images_output_path + " already exists")
else:
    print("Running /real-image-suggester")
    running_skill_processes.append(("/real-image-suggester", subprocess.Popen(build_claude_command(real_images_prompt), stdin=subprocess.DEVNULL)))

if os.path.exists(thumbnail_output_path):
    print("Skipping /youtube-thumbnail-prompt, " + thumbnail_output_path + " already exists")
else:
    print("Running /youtube-thumbnail-prompt")
    running_skill_processes.append(("/youtube-thumbnail-prompt", subprocess.Popen(build_claude_command(thumbnail_prompt), stdin=subprocess.DEVNULL)))

if os.path.exists(titles_output_path):
    print("Skipping /titles-json-maker, " + titles_output_path + " already exists")
else:
    print("Running /titles-json-maker")
    running_skill_processes.append(("/titles-json-maker", subprocess.Popen(build_claude_command(titles_prompt), stdin=subprocess.DEVNULL)))

if os.path.exists(model_suggestions_output_path):
    print("Skipping /model_lookup_suggester, " + model_suggestions_output_path + " already exists")
else:
    print("Running /model_lookup_suggester")
    running_skill_processes.append(("/model_lookup_suggester", subprocess.Popen(build_claude_command(model_suggestions_prompt), stdin=subprocess.DEVNULL)))

# Wait for all of the parallel skills to finish before moving on, and say when each one is done
for skill_name, skill_process in running_skill_processes:
    skill_process.wait()
    print(skill_name + " finished")

try:
    # Step 3: make the scene images
    print_step_header("image_generator.py")
    subprocess.run([sys.executable, "src/image_generator.py", doc_name, narrative_path] + orientation_arguments, check=True)

    # Step 3a: make the narration audio for every scene (the Three.js animations are made as long as their narration)
    print_step_header("narration_voice_generator.py")
    subprocess.run([sys.executable, "src/narration_voice_generator.py", doc_name, narrative_path] + orientation_arguments, check=True)

    # Step 3b: make a Three.js animation (HTML file) for every scene with a Threejs-prompt, before you pick which animator each scene uses
    print_step_header("threejs_html_maker.py")
    subprocess.run([sys.executable, "src/threejs_html_maker.py", doc_name] + orientation_arguments, check=True)

    # Step 4: click the focal point on every scene image (a window opens), it is used by the zoom in the Krea and parallax animators
    focal_coords_path = doc_folder + "/focal_coords" + file_suffix + ".json"
    if os.path.exists(focal_coords_path):
        print("Skipping image_coords_extractor.py, " + focal_coords_path + " already exists")
    else:
        print_step_header("image_coords_extractor.py")
        subprocess.run([sys.executable, "src/image_coords_extractor.py", doc_name] + orientation_arguments, check=True)

    # Each project lists which animator makes each scene in its own animation_scenes_type.json, like:
    # {"parallax": ["scene_3", "scene_4"], "video": ["scene_1", "scene_5"], "render": ["scene_7", "scene_9"], "threejs": ["scene_2"]}
    animation_scenes_path = doc_folder + "/animation_scenes_type" + file_suffix + ".json"

    # Stop here if the file is missing or empty, so the user can fill it in and run again
    if not os.path.exists(animation_scenes_path) or open(animation_scenes_path).read().strip() == "":
        print(animation_scenes_path + " does not exist or is empty so orchestrator was ended")
        sys.exit()

    with open(animation_scenes_path) as animation_scenes_file:
        animation_scenes = json.load(animation_scenes_file)

    # Three empty lists also counts as empty, since there are no scenes to animate
    if len(animation_scenes["parallax"]) + len(animation_scenes["video"]) + len(animation_scenes["render"]) + len(animation_scenes["threejs"]) == 0:
        print(animation_scenes_path + " is empty so orchestrator was ended")
        sys.exit()

    # The lists can hold numbers (7) or names ("scene_7"). The animators need names like "scene_7", so turn both into names
    parallax_scene_names = ["scene_" + str(scene_entry).replace("scene_", "") for scene_entry in animation_scenes["parallax"]]
    video_scene_names = ["scene_" + str(scene_entry).replace("scene_", "") for scene_entry in animation_scenes["video"]]

    # The Blender steps are commented out for now, the Three.js renderer below replaces them
    # # Step 5: write a Blender script and render a still for every render scene, one scene at a time
    # # Count the stills before and after, so we know if this run made new ones
    # renders_folder = "renders/" + doc_name
    # stills_before_count = len(glob.glob(renders_folder + "/scene_*.jpg"))
    # print_step_header("blender_scenes_maker.py")
    # subprocess.run([sys.executable, "src/blender_scenes_maker.py", doc_name] + orientation_arguments, check=True)
    # stills_after_count = len(glob.glob(renders_folder + "/scene_*.jpg"))

    # # New stills were made, so stop here and let the user check them before the slow video renders
    # if stills_after_count > stills_before_count:
    #     print(str(stills_after_count - stills_before_count) + " new Blender stills were made in " + renders_folder)
    #     print("Check them, delete any you want remade, then run the orchestrator again. Orchestrator was ended")
    #     sys.exit()

    # # Step 6: render the Blender videos and make their narrated clips
    # print_step_header("blender_scene_renderer.py")
    # subprocess.run([sys.executable, "src/blender_scene_renderer.py", doc_name] + orientation_arguments, check=True)

    # Step 5: record the animations of the scenes picked as threejs in animation_scenes_type.json and make their narrated clips
    print_step_header("threejs_scene_renderer.py")
    subprocess.run([sys.executable, "src/threejs_scene_renderer.py", doc_name] + orientation_arguments, check=True)

    # Step 7: animate the video scenes with Krea
    print_step_header("animate_krea.py")
    subprocess.run([sys.executable, "src/animate_krea.py", doc_name, narrative_path] + video_scene_names + orientation_arguments, check=True)

    # Step 8: animate the parallax scenes
    print_step_header("animate_parallax.py")
    subprocess.run([sys.executable, "src/animate_parallax.py", doc_name, narrative_path] + parallax_scene_names + orientation_arguments, check=True)

    # Step 9: join every scene clip into the final video (it also adds the subtitles)
    print_step_header("final_video_generator.py")
    subprocess.run([sys.executable, "src/final_video_generator.py", doc_name, narrative_path] + orientation_arguments, check=True)

    # Last step: write the YouTube description with the same doc name
    description_output_path = doc_folder + "/description" + file_suffix + ".txt"
    if os.path.exists(description_output_path):
        print("Skipping /youtube-description-maker, " + description_output_path + " already exists")
    else:
        print_step_header("/youtube-description-maker")
        description_prompt = "/youtube-description-maker Read the narrative from " + narrative_path + "."
        if is_vertical:
            description_prompt += " Add --orientation vertical when you run description_attribution_generator.py. Get the chapter times from videos/" + doc_name + "/final_video-mobile.srt and subtract 2.5 seconds instead of 4, because the title cards are shorter."
        # Claude's printed reply goes to the terminal, so the output shows here
        subprocess.run(build_claude_command(description_prompt), stdin=subprocess.DEVNULL, check=True)
        print("/youtube-description-maker finished")
finally:
    # Runs even if a step crashes: kill every ffmpeg process so they don't pile up in memory
    subprocess.run(["pkill", "-9", "-i", "ffmpeg"])

    # Kill every python process, including other orchestrator runs (-i because macOS can name it "Python")
    # On macOS pkill skips its own parents, so this orchestrator survives and exits normally
    subprocess.run(["pkill", "-9", "-i", "python"])

print("Done! Final video is in videos/" + doc_name + "/final_video" + file_suffix + ".mp4")



#the tidbit archive
