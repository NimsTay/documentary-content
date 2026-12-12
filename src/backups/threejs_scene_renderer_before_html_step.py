# Makes a narrated 1080p clip for every scene listed under "threejs" in inputs/<doc_name>/animation_scenes_type.json (the prompt comes from the scene's "Threejs-prompt:" in narrative.md).
# For each of those scenes:
#   1. starts a new headless Claude session that runs the /threejs-animation-maker skill with the Threejs prompt, "16:9" and
#      the duration of the scene's audio clip, the skill's HTML is saved as <doc_name>/scene_N.html (inside the documentary-content folder)
#   2. opens the HTML in a headless Chromium (Playwright) and records it for as long as the audio, the raw recording is kept in videos/<doc_name>/threejs_renders/
#   3. if the scene has a real photo (images/<doc_name>/real_photos/scene_N.*) it fades in over the video with its caption
#   4. the clip is made 1080p with ffmpeg, drifts to black as the audio ends, and the narration from audio/<doc_name>/scene_N.* is attached
# The finished clip is saved as videos/<doc_name>/animated_narrated_clips/scene_N.mp4 (where final_video_generator.py looks for it).
# The subtitles for the whole video are added later by final_video_generator.py, like for the Krea and parallax clips.
# Scenes whose finished clip already exists are skipped. If the HTML or the raw recording already exists, that step is skipped.
# One time setup: pip install playwright && playwright install chromium
# TO RUN (from the documentary-content folder): python src/threejs_scene_renderer.py <doc_name>
# Add --orientation vertical for the 9:16 mobile version: its input and output files all end with "-mobile" (scene_1-mobile.png, narrative-mobile.md)
import glob
import json
import os
import re
import subprocess
import sys
import time
import cv2
import numpy as np
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
from orientation_settings import is_vertical, file_suffix, video_width, video_height, screen_ratio

# The doc name is passed in by the orchestrator
doc_name = sys.argv[1]

# Folders are found relative to this file so the script works from any directory
content_folder = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
narrative_path = os.path.join(content_folder, "inputs", doc_name, "narrative" + file_suffix + ".md")
animation_scenes_path = os.path.join(content_folder, "inputs", doc_name, "animation_scenes_type" + file_suffix + ".json")
captions_path = os.path.join(content_folder, "inputs", doc_name, "real_images_suggestions" + file_suffix + ".md")
audio_folder = os.path.join(content_folder, "audio", doc_name)
real_photos_folder = os.path.join(content_folder, "images", doc_name, "real_photos")  # real photos named like scene_3.jpg are overlaid on scene 3
# The HTML animations made by the skill are saved here as scene_N.html
html_folder = os.path.join(content_folder, doc_name)
videos_folder = os.path.join(content_folder, "videos", doc_name)
raw_recordings_folder = os.path.join(videos_folder, "threejs_renders")
# Finished clips (animation + narration) go here, scenes already in this folder are not made again
clips_folder = os.path.join(videos_folder, "animated_narrated_clips")
os.makedirs(html_folder, exist_ok=True)
os.makedirs(raw_recordings_folder, exist_ok=True)
os.makedirs(clips_folder, exist_ok=True)

# Full path to the Claude Code CLI, since ~/.local/bin is not on the terminal's PATH
claude_cli_path = os.path.expanduser("~/.local/bin/claude")

# The claude CLI logs in with the session token from .env, but it only reads it from a variable named CLAUDE_CODE_OAUTH_TOKEN
load_dotenv()
os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = os.environ["CLAUDE_SHORT_LIVED_TOKEN"]

# Tools Claude Code is allowed to use without asking, since it runs headless (no one to approve prompts)
claude_allowed_tools = "Read Write Edit Bash WebSearch WebFetch"

# Video settings (the width and height come from orientation_settings.py)
frames_per_second = 24
fade_to_black_seconds = 1.5      # the clip drifts to black over the last this-many seconds of the audio

# Real photo overlay settings (same values as animate_krea.py and blender_scene_renderer.py)
photo_width_fraction = 0.8 if is_vertical else 0.42      # photo is this fraction of the video width (it is also kept under photo_height_fraction of the height)
photo_height_fraction = 0.27 if is_vertical else 0.58     # small enough that the photo caption stays above the subtitles
photo_start_seconds = 0.5        # when the photo starts fading in
photo_screen_fraction = 0.5      # how much of the scene the photo is fully shown for (0.5 = half), the fade in and dissolve are extra
photo_fade_in_seconds = 1.5      # how long the photo takes to slowly fade in
photo_dissolve_seconds = 1.5     # how long the photo takes to dissolve back into the video
photo_slow_zoom = 0.03           # the photo grows by this fraction over its time on screen
photo_border_pixels = 12         # white border around the photo
shadow_margin_pixels = 30        # how far the soft shadow spreads around the photo
shadow_strength = 0.5            # 0 = no shadow, 1 = fully black shadow
background_darken = 0.3          # how much the background dims while the photo is showing
caption_font_file = "/System/Library/Fonts/Helvetica.ttc"  # font used for the caption under the photo
caption_font_size = 32 if is_vertical else 28           # caption text size in pixels
caption_padding_pixels = 14      # empty space around the caption text


def get_media_seconds(media_path):
    # Ask ffprobe (comes with ffmpeg) how long a video or audio file is
    ffprobe_output = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", media_path])
    return float(ffprobe_output)


def get_threejs_scene_numbers():
    # The "threejs" list can hold numbers (7) or names ("scene_7"), so turn both into numbers, in order
    with open(animation_scenes_path) as animation_scenes_file:
        animation_scenes = json.load(animation_scenes_file)
    return sorted(int(str(scene_entry).replace("scene_", "")) for scene_entry in animation_scenes["threejs"])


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


def make_html_with_claude(threejs_prompt, audio_seconds, html_path):
    # Starts a new headless Claude session that runs the /threejs-animation-maker skill with all three of its inputs
    skill_prompt = ("/threejs-animation-maker Animation prompt: " + threejs_prompt
                    + " Screen ratio: a " + screen_ratio + " video. Duration: " + str(round(audio_seconds, 2)) + " seconds."
                    + " You are running non-interactively with no user to answer questions. Do not ask anything, all three inputs are given."
                    + " Save the single HTML file to exactly this path, overwriting it if it exists: " + html_path
                    + " Do not publish an artifact and do not open or run the HTML.")
    subprocess.run([claude_cli_path, "-p", skill_prompt, "--allowedTools", claude_allowed_tools], stdin=subprocess.DEVNULL, check=True)


def record_html_with_chromium(html_path, record_seconds, raw_video_path):
    # Opens the HTML in headless Chromium at 1080p and records the screen for record_seconds, then saves the recording as raw_video_path
    recording_temp_folder = raw_video_path + "_temp"
    with sync_playwright() as playwright:
        # SwiftShader lets headless Chromium run WebGL even without a graphics window
        browser = playwright.chromium.launch(args=["--ignore-gpu-blocklist", "--enable-unsafe-swiftshader"])
        context = browser.new_context(viewport={"width": video_width, "height": video_height}, record_video_dir=recording_temp_folder, record_video_size={"width": video_width, "height": video_height})
        page = context.new_page()
        recording_start_time = time.time()
        # networkidle waits until the three.js files from the CDN have loaded, so the animation is ready to play
        page.goto("file://" + html_path, wait_until="networkidle")
        # The recording started before the page loaded, so remember how long the loading took, it is cut off the start later
        load_seconds = time.time() - recording_start_time
        page.wait_for_timeout(record_seconds * 1000)
        # The video file is only written once the page is closed
        page.close()
        context.close()
        browser.close()

    # Cut the loading off the start and keep exactly record_seconds, then make it 1080p at our frame rate
    recorded_video_path = glob.glob(recording_temp_folder + "/*.webm")[0]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(load_seconds), "-i", recorded_video_path, "-t", str(record_seconds), "-vf", f"scale={video_width}:{video_height}:flags=lanczos,fps={frames_per_second}", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", raw_video_path], check=True)
    os.remove(recorded_video_path)
    os.rmdir(recording_temp_folder)


def get_caption(suggestions_path, scene_number):
    # Find the "## Scene N" section in real_images_suggestions.md, then return the text of its first "caption" line (or None)
    if not os.path.exists(suggestions_path):
        return None
    suggestions_text = open(suggestions_path).read()
    scene_sections = re.split(r"^## Scene ", suggestions_text, flags=re.MULTILINE)
    for scene_section in scene_sections:
        if re.match(str(scene_number) + r"\b", scene_section):
            caption_match = re.search(r'"caption":\s*"(.*?)"\s*$', scene_section, flags=re.MULTILINE)
            return caption_match.group(1) if caption_match else None
    return None


def add_caption_strip(framed_photo, caption):
    # Add a white strip with the caption text under the photo (text is wrapped onto several lines to fit the photo width)
    font = ImageFont.truetype(caption_font_file, caption_font_size)
    max_text_width = framed_photo.shape[1] - 2 * caption_padding_pixels
    lines = []
    current_line = ""
    for word in caption.split():
        test_line = (current_line + " " + word).strip()
        if font.getlength(test_line) > max_text_width and current_line:
            lines.append(current_line)
            current_line = word
        else:
            current_line = test_line
    lines.append(current_line)

    # Draw the lines in black on a white strip as wide as the photo
    line_height = caption_font_size + 8
    strip_height = line_height * len(lines) + 2 * caption_padding_pixels
    strip = Image.new("RGB", (framed_photo.shape[1], strip_height), (255, 255, 255))
    pen = ImageDraw.Draw(strip)
    for line_number, line in enumerate(lines):
        line_x = (framed_photo.shape[1] - font.getlength(line)) / 2
        pen.text((line_x, caption_padding_pixels + line_number * line_height), line, font=font, fill=(0, 0, 0))

    # PIL uses RGB and OpenCV uses BGR, so flip the colors before stacking the strip under the photo
    strip_bgr = np.array(strip)[:, :, ::-1]
    return np.vstack([framed_photo, strip_bgr])


def load_framed_photo(photo_path, caption):
    # Load the real photo, shrink it to fit the video, add a white border and the caption strip (if there is a caption)
    photo = cv2.imread(photo_path)
    photo_height, photo_width = photo.shape[:2]
    shrink = min(video_width * photo_width_fraction / photo_width, video_height * photo_height_fraction / photo_height)
    photo = cv2.resize(photo, (round(photo_width * shrink), round(photo_height * shrink)), interpolation=cv2.INTER_AREA)
    white = (255, 255, 255)
    framed_photo = cv2.copyMakeBorder(photo, photo_border_pixels, photo_border_pixels, photo_border_pixels, photo_border_pixels, cv2.BORDER_CONSTANT, value=white)
    if caption:
        framed_photo = add_caption_strip(framed_photo, caption)
    return framed_photo


def overlay_photo(frame, framed_photo, photo_zoom, photo_alpha):
    # Draw the photo (with a soft shadow) in the middle of the frame. photo_alpha 0 = invisible, 1 = fully visible.
    frame_height, frame_width = frame.shape[:2]
    photo = cv2.resize(framed_photo, None, fx=photo_zoom, fy=photo_zoom, interpolation=cv2.INTER_LINEAR)
    photo_height, photo_width = photo.shape[:2]
    left = (frame_width - photo_width) // 2
    top = (frame_height - photo_height) // 2

    # Soft shadow: a blurred white box on a slightly bigger canvas, used to darken the frame behind the photo
    margin = shadow_margin_pixels
    shadow = np.zeros((photo_height + 2 * margin, photo_width + 2 * margin), np.float32)
    shadow[margin:margin + photo_height, margin:margin + photo_width] = 1
    shadow = cv2.GaussianBlur(shadow, (0, 0), margin / 2)
    shadow_area = frame[top - margin:top + photo_height + margin, left - margin:left + photo_width + margin]
    shadow_area *= (1 - shadow_strength * photo_alpha * shadow)[:, :, None]

    # Blend the photo over the frame
    photo_area = frame[top:top + photo_height, left:left + photo_width]
    photo_area[:] = photo_area * (1 - photo_alpha) + photo * photo_alpha
    return frame


def make_narrated_clip(raw_video_path, audio_path, clip_path, photo_path, caption):
    # Adds the real photo, the fade to black and the narration to the raw recording
    audio_seconds = get_media_seconds(audio_path)

    # Decoder: sends us the frames of the raw recording one by one
    decoder = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", raw_video_path, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)

    # Encoder: takes our finished frames, adds the audio file and writes the mp4
    encoder = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{video_width}x{video_height}", "-r", str(frames_per_second), "-i", "-", "-i", audio_path, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", clip_path], stdin=subprocess.PIPE)

    # Load the real photo once if this scene has one
    framed_photo = None
    if photo_path:
        framed_photo = load_framed_photo(photo_path, caption)
    photo_end_seconds = photo_start_seconds + photo_fade_in_seconds + audio_seconds * photo_screen_fraction + photo_dissolve_seconds

    total_output_frames = int(audio_seconds * frames_per_second)
    frame = None

    for frame_number in range(total_output_frames):
        seconds_so_far = frame_number / frames_per_second
        frame_bytes = decoder.stdout.read(video_width * video_height * 3)
        # If the recording runs a frame short, the last frame is shown again
        if len(frame_bytes) == video_width * video_height * 3:
            frame = np.frombuffer(frame_bytes, np.uint8).reshape(video_height, video_width, 3).astype(np.float32)
        frame_to_edit = frame.copy()

        # Real photo: fades in, grows slowly, fades out. The background dims while it shows.
        if framed_photo is not None:
            fade_in_amount = (seconds_so_far - photo_start_seconds) / photo_fade_in_seconds
            fade_out_amount = (photo_end_seconds - seconds_so_far) / photo_dissolve_seconds
            photo_alpha = min(1.0, max(0.0, min(fade_in_amount, fade_out_amount)))
            if photo_alpha > 0:
                time_on_screen = (seconds_so_far - photo_start_seconds) / (photo_end_seconds - photo_start_seconds)
                photo_zoom = 1 + photo_slow_zoom * time_on_screen
                frame_to_edit = frame_to_edit * (1 - background_darken * photo_alpha)
                frame_to_edit = overlay_photo(frame_to_edit, framed_photo, photo_zoom, photo_alpha)

        # Drift to black as the audio ends
        seconds_left = audio_seconds - seconds_so_far
        if seconds_left < fade_to_black_seconds:
            frame_to_edit = frame_to_edit * (seconds_left / fade_to_black_seconds)

        encoder.stdin.write(np.clip(frame_to_edit, 0, 255).astype("uint8").tobytes())

    encoder.stdin.close()
    encoder.wait()
    # The decoder may still have unread frames, so stop it instead of waiting for it
    decoder.kill()


threejs_scene_numbers = get_threejs_scene_numbers()
threejs_prompts = get_threejs_prompts(narrative_path)
print("Three.js scenes to make: " + str(threejs_scene_numbers))

for scene_position, scene_number in enumerate(threejs_scene_numbers, start=1):
    scene_name = "scene_" + str(scene_number) + file_suffix
    html_path = os.path.join(html_folder, scene_name + ".html")
    raw_video_path = os.path.join(raw_recordings_folder, scene_name + ".mp4")
    clip_path = os.path.join(clips_folder, scene_name + ".mp4")
    print("\n########## " + scene_name + " (" + str(scene_position) + " of " + str(len(threejs_scene_numbers)) + ") ##########", flush=True)

    # Skip scenes whose finished video is already in the animated_narrated_clips folder
    if os.path.exists(clip_path):
        print("Skipping " + scene_name + ", " + clip_path + " already exists")
        continue

    # Skip scenes listed as threejs that have no Threejs-prompt in narrative.md
    if scene_number not in threejs_prompts:
        print("Skipping " + scene_name + ", no Threejs-prompt in " + narrative_path)
        continue

    # Skip scenes with no narration audio because there is nothing to match the length to
    audio_files = glob.glob(os.path.join(audio_folder, scene_name + ".*"))
    if not audio_files:
        print("Skipping " + scene_name + ", no audio in " + audio_folder)
        continue
    audio_seconds = get_media_seconds(audio_files[0])

    # Only ask Claude if there is no HTML yet
    if os.path.exists(html_path):
        print("Skipping the Claude session, " + html_path + " already exists")
    else:
        print("Making the HTML for " + scene_name + " with /threejs-animation-maker, duration " + str(round(audio_seconds, 2)) + " seconds", flush=True)
        make_html_with_claude(threejs_prompts[scene_number], audio_seconds, html_path)

    # Only record the HTML if there is no raw recording yet
    if os.path.exists(raw_video_path):
        print("Skipping the recording, " + raw_video_path + " already exists")
    else:
        print("Recording " + html_path + " for " + str(round(audio_seconds, 2)) + " seconds", flush=True)
        record_html_with_chromium(html_path, audio_seconds, raw_video_path)

    # Use a real photo for this scene if one exists, e.g. real_photos/scene_3.jpg
    photo_files = glob.glob(os.path.join(real_photos_folder, scene_name + ".*"))
    photo_path = photo_files[0] if photo_files else None
    # The caption for this scene's real photo
    caption = get_caption(captions_path, scene_number)

    print("Making " + clip_path + (" with real photo" if photo_path else " without real photo"), flush=True)
    make_narrated_clip(raw_video_path, audio_files[0], clip_path, photo_path, caption)
    print("Finished " + scene_name, flush=True)

print("\nDone! Three.js clips saved in " + clips_folder)
