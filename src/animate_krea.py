# TO RUN (from the documentary-content folder): python src/animate_krea.py <doc_name> <narrative_path> scene_1 scene_5
# For every listed scene that has an image in images/<doc_name>/ (scene_1.png, scene_5.png, ...) and audio in audio/<doc_name>/:
#   1. (Krea call is commented out for now) animates the image with Krea using the scene's "* Direction:" line, the raw video is kept in videos/<doc_name>/raw/
#   2. upscales the raw video to 1080p with ffmpeg
#   3. the video is slowed down to last min(12 seconds, audio length) at one steady slow speed.
#      If the audio is longer, the same slowed video loops from the start, and the clip drifts to black as the audio ends
#   4. if the scene has a real photo (images/<doc_name>/real_photos/scene_N.*) it fades in over the video, stays for half the audio,
#      and dissolves out (same look as animate_parallax.py)
# The finished clip (with the audio) is saved as videos/<doc_name>/animated_narrated_clips/scene_N.mp4
import glob
import os
import re
import subprocess
import sys
import time
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import requests
from dotenv import load_dotenv
import video_effects_generator
load_dotenv()

# Krea API settings (set KREA_KEY in your .env)
API_BASE = "https://api.krea.ai"
HEADERS = {"Authorization": f"Bearer {os.environ['KREA_KEY']}"}
VIDEO_MODEL_ENDPOINT = f"{API_BASE}/generate/video/bytedance/seedance-1.0-pro-fast"
VIDEO_RESOLUTION = "720p"
PHOTO_SCENE_KREA_SECONDS = 7        # length asked from Krea for scenes with a real photo (slowed down to match the audio)
MAX_VIDEO_SECONDS = 12              # the raw video is slowed to play over this long, then it loops from the start until the audio ends
FADE_TO_BLACK_SECONDS = 1.5         # the clip drifts to black over the last this-many seconds of the audio
LOOP_TRANSITION_SECONDS = 0.8       # when the video loops, halftone dots sweep across the old last frame to reveal the restarted video
LOOP_DOT_SPACING = 36               # pixels between halftone dots in the loop transition (bigger = bigger dots)
LOOP_DOT_ANGLE = 45                 # angle of the halftone dot grid in degrees

# Output video settings
OUTPUT_WIDTH = 1920
OUTPUT_HEIGHT = 1080
FRAMES_PER_SECOND = 24

# Real photo overlay settings (same values as animate_parallax.py)
photo_width_fraction = 0.42      # photo is this fraction of the video width (it is also kept under photo_height_fraction of the height)
photo_height_fraction = 0.58     # small enough that the photo caption stays above the subtitles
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
caption_font_size = 28           # caption text size in pixels
caption_padding_pixels = 14      # empty space around the caption text

# The doc name and narrative path are passed in by the orchestrator
doc_name = sys.argv[1]
narrative_path = sys.argv[2]
# Only the scenes listed after the first two arguments (e.g. scene_1) are made here
video_scenes = sys.argv[3:]

# Folders are found relative to this file so the script works from any directory
CONTENT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
images_folder = os.path.join(CONTENT_ROOT, "images", doc_name)
real_photos_folder = os.path.join(images_folder, "real_photos")
audio_folder = os.path.join(CONTENT_ROOT, "audio", doc_name)
videos_folder = os.path.join(CONTENT_ROOT, "videos", doc_name)
raw_videos_folder = os.path.join(videos_folder, "raw")
os.makedirs(raw_videos_folder, exist_ok=True)
# Finished clips (animation + narration) go here, scenes already in this folder are not made again
clips_folder = os.path.join(videos_folder, "animated_narrated_clips")
os.makedirs(clips_folder, exist_ok=True)


def get_direction_prompt(narrative_path, scene_number):
    # Find the "Scene #N" header, then return the text of the next Direction line
    # The line can be written as "- Direction: ...", "* Direction: ..." or "Direction: ..." depending on the narrative file
    found_scene = False
    with open(narrative_path) as narrative_file:
        for line in narrative_file:
            line_without_bullet = line.strip().lstrip("#*- ").strip()
            if line_without_bullet.lower() == f"scene #{scene_number}":
                found_scene = True
            elif found_scene and line_without_bullet.startswith("Direction:"):
                return line_without_bullet.replace("Direction:", "").strip()


def upload_image_to_krea(image_path):
    # Upload the local file so Krea gives us a URL we can use as the start image
    # Retry a few times because the connection to Krea sometimes drops with an SSL error
    for attempt in range(3):
        try:
            with open(image_path, "rb") as image_file:
                response = requests.post(f"{API_BASE}/assets", headers=HEADERS, files={"file": (os.path.basename(image_path), image_file, "image/png")})
            return response.json()["image_url"]
        except requests.exceptions.SSLError:
            print("Upload failed with an SSL error, retrying (attempt", attempt + 1, "of 3)")
            time.sleep(5)

    # Final attempt without a try/except so the real error shows if it still fails
    with open(image_path, "rb") as image_file:
        response = requests.post(f"{API_BASE}/assets", headers=HEADERS, files={"file": (os.path.basename(image_path), image_file, "image/png")})
    return response.json()["image_url"]


def start_video_job(start_image_url, prompt, video_seconds):
    # Ask Krea to animate the image with Seedance 1.0 Pro Fast
    body = {"prompt": prompt, "start_image": start_image_url, "aspect_ratio": "16:9", "resolution": VIDEO_RESOLUTION, "duration": video_seconds}
    response = requests.post(VIDEO_MODEL_ENDPOINT, headers=HEADERS, json=body)
    # Show what Krea answered so a missing job_id has a visible reason
    print("Krea start job response:", response.status_code, response.text)
    return response.json()["job_id"]


def wait_for_video_url(job_id):
    # Check the job every few seconds until it is finished
    while True:
        job = requests.get(f"{API_BASE}/jobs/{job_id}", headers=HEADERS).json()
        print("job status:", job["status"])
        if job["status"] == "completed":
            return job["result"]["urls"][0]
        time.sleep(5)


def download_video(video_url, save_path):
    # Save the finished video to disk
    video_bytes = requests.get(video_url).content
    with open(save_path, "wb") as video_file:
        video_file.write(video_bytes)


def get_media_seconds(media_path):
    # Ask ffprobe (comes with ffmpeg) how long a video or audio file is
    result = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", media_path], capture_output=True, text=True)
    return float(result.stdout.strip())


def get_caption(suggestions_path, scene_number):
    # Find the "## Scene N" section in real_images_suggestions.md, then return the text of its first "caption" line (or None)
    if not os.path.exists(suggestions_path):
        return None
    suggestions_text = open(suggestions_path).read()
    scene_sections = re.split(r"^## Scene ", suggestions_text, flags=re.MULTILINE)
    for scene_section in scene_sections:
        if re.match(scene_number + r"\b", scene_section):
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


def load_framed_photo(photo_path, output_width, output_height, caption=None):
    # Load the real photo, shrink it to fit the video, add a white border and the caption strip (if there is a caption)
    photo = cv2.imread(photo_path)
    photo_height, photo_width = photo.shape[:2]
    shrink = min(output_width * photo_width_fraction / photo_width, output_height * photo_height_fraction / photo_height)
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


def get_usable_raw_seconds(raw_video_path):
    # Some Krea videos fade to black in their last moment. Looping from there would flash a black frame each loop,
    # so find the last frame that is still at least half as bright as the clip normally is, and only use the video up to there.
    # Frames are read tiny (64x36) because only their brightness matters
    decoder = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", raw_video_path, "-vf", "scale=64:36", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    frame_brightness_list = []
    while True:
        frame_bytes = decoder.stdout.read(64 * 36)
        if len(frame_bytes) < 64 * 36:
            break
        frame_brightness_list.append(np.frombuffer(frame_bytes, np.uint8).mean())
    decoder.wait()
    bright_enough = np.median(frame_brightness_list) * 0.5
    last_good_frame = max(index for index, brightness in enumerate(frame_brightness_list) if brightness >= bright_enough)
    return (last_good_frame + 1) / FRAMES_PER_SECOND


def start_decoder(raw_video_path, raw_seconds):
    # Decoder: upscale the raw video to 1080p and send us its frames at normal speed (we slow it down ourselves)
    video_filter = f"scale={OUTPUT_WIDTH}:{OUTPUT_HEIGHT}:flags=lanczos"
    return subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", raw_video_path, "-t", str(raw_seconds), "-vf", video_filter, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)


def read_frame(decoder):
    # Read the next 1080p frame from ffmpeg as a float picture, or None when the video has ended
    frame_bytes = decoder.stdout.read(OUTPUT_WIDTH * OUTPUT_HEIGHT * 3)
    if len(frame_bytes) < OUTPUT_WIDTH * OUTPUT_HEIGHT * 3:
        return None
    return np.frombuffer(frame_bytes, np.uint8).reshape(OUTPUT_HEIGHT, OUTPUT_WIDTH, 3).astype(np.float32)


def make_clip(raw_video_path, audio_path, final_video_path, photo_path, caption):
    audio_seconds = get_media_seconds(audio_path)
    # only the part of the raw video before any fade to black at the end
    raw_seconds = get_usable_raw_seconds(raw_video_path)

    # The raw video is slowed down to play over 12 seconds (or the whole audio if that is shorter) at one steady speed,
    # then loops from the start for as long as the audio keeps going
    move_seconds = min(MAX_VIDEO_SECONDS, audio_seconds)
    slow_speed = raw_seconds / move_seconds

    decoder = start_decoder(raw_video_path, raw_seconds)

    # Encoder: takes our finished frames, adds the audio file and writes the mp4
    encoder = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OUTPUT_WIDTH}x{OUTPUT_HEIGHT}", "-r", str(FRAMES_PER_SECOND), "-i", "-", "-i", audio_path, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", final_video_path], stdin=subprocess.PIPE)

    # Load the real photo once if this scene has one
    framed_photo = None
    if photo_path:
        framed_photo = load_framed_photo(photo_path, OUTPUT_WIDTH, OUTPUT_HEIGHT, caption)
    photo_end_seconds = photo_start_seconds + photo_fade_in_seconds + audio_seconds * photo_screen_fraction + photo_dissolve_seconds

    # Only two raw frames are kept in memory at a time: the one just before the current moment and the one just after
    raw_frame_number = 0
    raw_frame = read_frame(decoder)
    next_raw_frame = read_frame(decoder)

    total_output_frames = int(audio_seconds * FRAMES_PER_SECOND)

    # For the loop transition: how far every pixel is from the middle of its halftone dot (made once),
    # and how far across the screen each column is (0 at the left edge, 1 at the right)
    dot_distance = video_effects_generator.get_screen_distance(OUTPUT_WIDTH, OUTPUT_HEIGHT, LOOP_DOT_SPACING, LOOP_DOT_ANGLE)
    screen_x_fraction = np.tile(np.linspace(0, 1, OUTPUT_WIDTH, dtype=np.float32), (OUTPUT_HEIGHT, 1))
    previous_frame = None
    outgoing_frame = None
    loop_transition_start = -1

    for frame_number in range(total_output_frames):
        seconds_so_far = frame_number / FRAMES_PER_SECOND

        # Work out where in the raw video we are (in frames, e.g. 41.3 = a bit after frame 41). The % wraps it back to the start to loop
        raw_position = (slow_speed * seconds_so_far % raw_seconds) * FRAMES_PER_SECOND

        # The loop went back to the start: restart the decoder so it reads the video from its first frame again
        if int(raw_position) < raw_frame_number:
            decoder.kill()
            decoder = start_decoder(raw_video_path, raw_seconds)
            raw_frame_number = 0
            raw_frame = read_frame(decoder)
            next_raw_frame = read_frame(decoder)
            # Keep the last frame before the loop so the halftone transition can cover it with the restarted video
            outgoing_frame = previous_frame
            loop_transition_start = seconds_so_far

        # Step forward to the frame we need
        while raw_frame_number < int(raw_position) and next_raw_frame is not None:
            raw_frame = next_raw_frame
            next_raw_frame = read_frame(decoder)
            raw_frame_number += 1

        # Blend the two neighbouring raw frames so slow motion looks smooth instead of stepping from frame to frame
        if next_raw_frame is None:
            frame = raw_frame.copy()
        else:
            blend_amount = raw_position - int(raw_position)
            frame = raw_frame * (1 - blend_amount) + next_raw_frame * blend_amount

        # Remember this frame in case the next one starts a loop
        previous_frame = frame

        # Loop transition: halftone dots grow from left to right, showing the restarted video inside them,
        # until they join and the old last frame is gone
        transition_progress = (seconds_so_far - loop_transition_start) / LOOP_TRANSITION_SECONDS
        if outgoing_frame is not None and transition_progress < 1:
            # the sweep: columns on the left get full dots first, the right side catches up as the progress reaches 1
            dot_coverage = np.clip(transition_progress * 2 - screen_x_fraction, 0, 1)
            # 0.72 * sqrt(coverage) is the dot radius, at full coverage the dots touch and fill the whole screen
            inside_dot = dot_distance < 0.72 * np.sqrt(dot_coverage)
            frame = np.where(inside_dot[:, :, None], frame, outgoing_frame)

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
        if seconds_left < FADE_TO_BLACK_SECONDS:
            frame = frame * (seconds_left / FADE_TO_BLACK_SECONDS)

        encoder.stdin.write(np.clip(frame, 0, 255).astype("uint8").tobytes())

    encoder.stdin.close()
    encoder.wait()
    # The decoder may still have unread frames, so stop it instead of waiting for it
    decoder.kill()


# Go through every scene image in number order (so scene_2 comes before scene_10)
image_paths = glob.glob(images_folder + "/scene_*.png")
image_paths.sort(key=lambda path: int(re.findall(r"\d+", os.path.basename(path))[0]))

for image_path in image_paths:
    scene_number = re.findall(r"\d+", os.path.basename(image_path))[0]
    raw_video_path = f"{raw_videos_folder}/scene_{scene_number}.mp4"
    final_video_path = f"{clips_folder}/scene_{scene_number}.mp4"

    # Only make the scenes that were listed for this animator
    if f"scene_{scene_number}" not in video_scenes:
        continue

    # Skip scenes whose finished video is already in the animated_narrated_clips folder
    if os.path.exists(final_video_path):
        print("Skipping scene", scene_number, "- video already exists")
        continue

    # Skip scenes with no narration audio because there is nothing to match the length to
    audio_files = glob.glob(f"{audio_folder}/scene_{scene_number}.*")
    if not audio_files:
        print("Skipping scene", scene_number, "- no audio in", audio_folder)
        continue

    # Use a real photo for this scene if one exists, e.g. real_photos/scene_3.jpg
    photo_files = glob.glob(f"{real_photos_folder}/scene_{scene_number}.*")
    photo_path = photo_files[0] if photo_files else None
    # The caption for this scene's real photo, from inputs/<doc_name>/real_images_suggestions.md
    caption = get_caption(os.path.join(CONTENT_ROOT, "inputs", doc_name, "real_images_suggestions.md"), scene_number)

    # The Krea call is commented out for now because the raw videos are already made. Turn it back on to make missing raw videos.
    # Scenes with a photo ask Krea for 7 seconds, scenes without one ask for 12 seconds.
    if not os.path.exists(raw_video_path):
        direction_prompt = get_direction_prompt(narrative_path, scene_number)
        print("Animating scene", scene_number, "with prompt:", direction_prompt)
        uploaded_image_url = upload_image_to_krea(image_path)
        job_id = start_video_job(uploaded_image_url, direction_prompt, PHOTO_SCENE_KREA_SECONDS)
        video_url = wait_for_video_url(job_id)
        download_video(video_url, raw_video_path)

    # Without Krea there is nothing to build the clip from unless the raw video is already on disk
    if not os.path.exists(raw_video_path):
        print("Skipping scene", scene_number, "- no raw video in", raw_videos_folder)
        continue

    print("Making", final_video_path, "with real photo" if photo_path else "without real photo")
    make_clip(raw_video_path, audio_files[0], final_video_path, photo_path, caption)

print("Done! Clips saved in", clips_folder)
