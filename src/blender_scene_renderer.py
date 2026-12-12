# Renders the Blender video for every "render" scene of a documentary and turns it into a finished narrated clip.
# For each scene listed under "render" in inputs/<doc_name>/animation_scenes_type.json:
#   1. runs renders/<doc_name>/scene_N.py (made by blender_scenes_maker.py) in Blender in video mode,
#      the raw render is kept in videos/<doc_name>/blender_renders/scene_N.mp4
#   2. if the scene has a real photo (images/<doc_name>/real_photos/scene_N.*) it fades in over the video with its caption
#   3. the clip drifts to black as the audio ends, and the narration from audio/<doc_name>/scene_N.* is attached
# The finished clip is saved as videos/<doc_name>/animated_narrated_clips/scene_N.mp4 (where final_video_generator.py looks for it).
# The subtitles for the whole video are added later by final_video_generator.py, like for the Krea and parallax clips.
# Scenes whose finished clip already exists are skipped. If only the raw render exists, the Blender render is skipped.
# TO RUN (from the documentary-content folder): python src/blender_scene_renderer.py <doc_name>
# Add --orientation vertical for the 9:16 mobile version: its input and output files all end with "-mobile" (scene_1-mobile.png, narrative-mobile.md)
import glob
import json
import math
import os
import re
import subprocess
import sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from orientation_settings import is_vertical, file_suffix, video_width, video_height, orientation_folder

# The doc name is passed in by the orchestrator
doc_name = sys.argv[1]

# Folders are found relative to this file so the script works from any directory
content_folder = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
animation_scenes_path = os.path.join(content_folder, "inputs", doc_name, orientation_folder, "animation_scenes_type" + file_suffix + ".json")
captions_path = os.path.join(content_folder, "inputs", doc_name, orientation_folder, "real_images_suggestions" + file_suffix + ".md")
audio_folder = os.path.join(content_folder, "audio", doc_name, orientation_folder)
real_photos_folder = os.path.join(content_folder, "images", doc_name, orientation_folder, "real_photos")  # real photos named like scene_3.jpg are overlaid on scene 3
# The Blender scripts made by blender_scenes_maker.py
renders_folder = os.path.join(content_folder, "renders", doc_name, orientation_folder)
videos_folder = os.path.join(content_folder, "videos", doc_name, orientation_folder)
raw_renders_folder = os.path.join(videos_folder, "blender_renders")
# Finished clips (render + narration) go here, scenes already in this folder are not made again
clips_folder = os.path.join(videos_folder, "animated_narrated_clips")
os.makedirs(raw_renders_folder, exist_ok=True)
os.makedirs(clips_folder, exist_ok=True)

# Full path to Blender
blender_path = "/Applications/Blender.app/Contents/MacOS/Blender"

# Video settings (the Blender scripts render 1920x1080 at 24 fps, or 1080x1920 for vertical, see orientation_settings.py)
frames_per_second = 24
fade_to_black_seconds = 1.5      # the clip drifts to black over the last this-many seconds of the audio

# Real photo overlay settings (same values as animate_krea.py and animate_parallax.py)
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


def get_render_scene_numbers():
    # The "render" list can hold numbers (7) or names ("scene_7"), so turn both into numbers, in order
    with open(animation_scenes_path) as animation_scenes_file:
        animation_scenes = json.load(animation_scenes_file)
    return sorted(int(str(scene_entry).replace("scene_", "")) for scene_entry in animation_scenes["render"])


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


def make_narrated_clip(render_video_path, audio_path, clip_path, photo_path, caption):
    # Adds the real photo, the fade to black and the narration to the raw Blender render
    audio_seconds = get_media_seconds(audio_path)

    # Decoder: sends us the frames of the Blender render one by one
    decoder = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", render_video_path, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)

    # Encoder: takes our finished frames, adds the audio file and writes the mp4
    encoder = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{video_width}x{video_height}", "-r", str(frames_per_second), "-i", "-", "-i", audio_path, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", clip_path], stdin=subprocess.PIPE)

    # Load the real photo once if this scene has one
    framed_photo = None
    if photo_path:
        framed_photo = load_framed_photo(photo_path, caption)
    photo_end_seconds = photo_start_seconds + photo_fade_in_seconds + audio_seconds * photo_screen_fraction + photo_dissolve_seconds

    total_output_frames = int(audio_seconds * frames_per_second)

    for frame_number in range(total_output_frames):
        seconds_so_far = frame_number / frames_per_second
        frame_bytes = decoder.stdout.read(video_width * video_height * 3)
        frame = np.frombuffer(frame_bytes, np.uint8).reshape(video_height, video_width, 3).astype(np.float32)

        # Real photo: fades in, grows slowly, fades out. The background dims while it shows.
        if framed_photo is not None:
            fade_in_amount = (seconds_so_far - photo_start_seconds) / photo_fade_in_seconds
            fade_out_amount = (photo_end_seconds - seconds_so_far) / photo_dissolve_seconds
            photo_alpha = min(1.0, max(0.0, min(fade_in_amount, fade_out_amount)))
            if photo_alpha > 0:
                time_on_screen = (seconds_so_far - photo_start_seconds) / (photo_end_seconds - photo_start_seconds)
                photo_zoom = 1 + photo_slow_zoom * time_on_screen
                frame = frame * (1 - background_darken * photo_alpha)
                frame = overlay_photo(frame, framed_photo, photo_zoom, photo_alpha)

        # Drift to black as the audio ends
        seconds_left = audio_seconds - seconds_so_far
        if seconds_left < fade_to_black_seconds:
            frame = frame * (seconds_left / fade_to_black_seconds)

        encoder.stdin.write(np.clip(frame, 0, 255).astype("uint8").tobytes())

    encoder.stdin.close()
    encoder.wait()
    # The render is rounded up to a whole frame so the decoder may have one left, stop it instead of waiting for it
    decoder.kill()


render_scene_numbers = get_render_scene_numbers()
print("Blender scenes to render: " + str(render_scene_numbers))

for scene_position, scene_number in enumerate(render_scene_numbers, start=1):
    scene_name = "scene_" + str(scene_number) + file_suffix
    script_path = os.path.join(renders_folder, scene_name + ".py")
    raw_video_path = os.path.join(raw_renders_folder, scene_name + ".mp4")
    # The video is rendered under this name first, so a half finished video is not mistaken for a done one
    unfinished_video_path = os.path.join(raw_renders_folder, scene_name + "_rendering.mp4")
    clip_path = os.path.join(clips_folder, scene_name + ".mp4")
    print("\n########## " + scene_name + " (" + str(scene_position) + " of " + str(len(render_scene_numbers)) + ") ##########", flush=True)

    # Skip scenes whose finished video is already in the animated_narrated_clips folder
    if os.path.exists(clip_path):
        print("Skipping " + scene_name + ", " + clip_path + " already exists")
        continue

    # Skip scenes with no Blender script yet, they are made by blender_scenes_maker.py
    if not os.path.exists(script_path):
        print("Skipping " + scene_name + ", no Blender script at " + script_path + " (run blender_scenes_maker.py first)")
        continue

    # Skip scenes with no narration audio because there is nothing to attach
    audio_files = glob.glob(os.path.join(audio_folder, scene_name + ".*"))
    if not audio_files:
        print("Skipping " + scene_name + ", no audio in " + audio_folder)
        continue

    # Only use Blender if there is no raw render yet
    if os.path.exists(raw_video_path):
        print("Skipping the Blender render, " + raw_video_path + " already exists")
    else:
        # "-- video <path>" tells the scene script to render the whole video instead of the middle still
        # --python-exit-code 1 makes Blender report a failure if the scene script has an error
        # The scene length matches the narration, rounded up to whole frames
        total_frames = math.ceil(get_media_seconds(audio_files[0]) * frames_per_second)
        print("Rendering the video for " + scene_name + " with Blender: " + str(total_frames) + " frames", flush=True)
        subprocess.run([blender_path, "--background", "--python-exit-code", "1", "--python", script_path, "--", "video", unfinished_video_path], check=True)
        # The render succeeded, so give the video its real name
        os.rename(unfinished_video_path, raw_video_path)
        print("Raw render saved to " + raw_video_path, flush=True)

    # Use a real photo for this scene if one exists, e.g. real_photos/scene_3.jpg
    photo_files = glob.glob(os.path.join(real_photos_folder, scene_name + ".*"))
    photo_path = photo_files[0] if photo_files else None
    # The caption for this scene's real photo
    caption = get_caption(captions_path, scene_number)

    print("Making " + clip_path + (" with real photo" if photo_path else " without real photo"), flush=True)
    make_narrated_clip(raw_video_path, audio_files[0], clip_path, photo_path, caption)
    print("Finished " + scene_name, flush=True)

print("\nDone! Blender clips saved in " + clips_folder)
