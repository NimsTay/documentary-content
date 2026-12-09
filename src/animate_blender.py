# Makes a Blender video for the listed scenes of a documentary, one after another, using Claude and the Blender MCP.
# Each scene is built from its Render prompt in the narrative file
# and lasts as long as its narration in audio/<doc_name>/scene_N.*
# For each scene:
#   open Blender -> one Claude run builds a detailed scene, saves it, then adds Poly Haven models and textures
#   -> close Blender -> render a still frame and the video -> kill any Blender process
#   -> if the scene has a real photo (images/<doc_name>/real_photos/scene_N.*) it fades in over the video with its caption,
#      the clip drifts to black as the audio ends, and the narration is attached
# The raw renders are kept in videos/<doc_name>/blender_renders/
# The finished clip (with the audio) is saved as videos/<doc_name>/animated_narrated_clips/scene_N.mp4
# Blender is opened and closed automatically and the MCP server starts by itself.
# WARNING: this force quits EVERY running Blender, so unsaved work in any Blender window is lost.
# If a scene's textured blend already exists, designing is skipped. If its raw render exists, rendering is skipped too.
# Scenes whose finished clip already exists are skipped, so you can stop and run it again to resume.
# TO RUN (from the documentary-content folder, caffeinate stops the Mac from going to sleep):
#   caffeinate -i python src/animate_blender.py <doc_name> <narrative_path> scene_7 scene_9
import glob
import json
import math
import os
import re
import socket
import subprocess
import sys
import time
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from dotenv import load_dotenv

# The doc name and narrative path are passed in by the orchestrator
doc_name = sys.argv[1]
narrative_path = sys.argv[2]
# Only the scenes listed after the first two arguments (e.g. scene_7) are made here
render_scenes = sys.argv[3:]

audio_folder = "audio/" + doc_name
real_photos_folder = "images/" + doc_name + "/real_photos"  # real photos named like scene_3.jpg are overlaid on scene 3
captions_path = "inputs/" + doc_name + "/real_images_suggestions.md"
renders_folder = os.path.abspath("videos/" + doc_name + "/blender_renders")
# Finished clips (render + narration) go here, scenes already in this folder are not made again
clips_folder = "videos/" + doc_name + "/animated_narrated_clips"

# Full paths to Blender, the Claude Code CLI and uvx (uvx starts the Blender MCP server)
blender_path = "/Applications/Blender.app/Contents/MacOS/Blender"
claude_cli_path = os.path.expanduser("~/.local/bin/claude")
uvx_path = "/opt/homebrew/bin/uvx"

# Sonnet at medium effort uses less of the usage limit
claude_model = "sonnet"
claude_effort = "medium"

# The port the Blender MCP server listens on
blender_mcp_port = 9876

# Tells Claude how to start the Blender MCP server, with its usage tracking turned off
blender_mcp_config = json.dumps({"mcpServers": {"blender": {"command": uvx_path, "args": ["mcp-for-blender"], "env": {"DISABLE_TELEMETRY": "true"}}}})

# Run inside Blender when it opens: turns off the startup popup so the default General scene is visible,
# and ticks Poly Haven. The add-on starts its server by itself.
blender_startup_code = "import bpy; bpy.context.preferences.view.show_splash = False; bpy.context.scene.blendermcp_use_polyhaven = True"

# Video settings
video_width = 1920
video_height = 1080
frames_per_second = 24
fade_to_black_seconds = 1.5      # the clip drifts to black over the last this-many seconds of the audio

# Real photo overlay settings (same values as animate_krea.py and animate_parallax.py)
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


def get_media_seconds(media_path):
    # Ask ffprobe (comes with ffmpeg) how long a video or audio file is
    ffprobe_output = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", media_path])
    return float(ffprobe_output)


def get_narration_frame_count(audio_path):
    narration_seconds = get_media_seconds(audio_path)
    print("Narration " + audio_path + " is " + str(round(narration_seconds, 2)) + " seconds", flush=True)
    # Round up so the video is never shorter than the narration
    return math.ceil(narration_seconds * frames_per_second)


def kill_all_blender_processes():
    print("Closing all Blender processes", flush=True)
    subprocess.run(["pkill", "-9", "-x", "Blender"])
    # Give the Mac a moment to free the memory and the port
    time.sleep(3)


def open_blender_with_mcp_server():
    print("Opening Blender", flush=True)
    subprocess.Popen([blender_path, "--python-expr", blender_startup_code])
    print("Waiting for the Blender MCP server to start", flush=True)
    # connect_ex gives 0 once something is listening on the port
    while socket.socket().connect_ex(("127.0.0.1", blender_mcp_port)) != 0:
        time.sleep(1)
    print("Blender MCP server is running", flush=True)


def run_claude_with_blender(step_name, claude_request):
    print("\n========== " + step_name + " ==========", flush=True)
    claude_command = [claude_cli_path, "-p", claude_request, "--model", claude_model, "--effort", claude_effort, "--mcp-config", blender_mcp_config, "--strict-mcp-config", "--allowedTools", "mcp__blender", "--output-format", "stream-json", "--verbose"]
    # stream-json makes Claude send one line of json for every thing it does, so we can print progress live
    claude_process = subprocess.Popen(claude_command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
    for output_line in claude_process.stdout:
        print_claude_progress(json.loads(output_line))
    if claude_process.wait() != 0:
        sys.exit(step_name + " failed, stopping")
    print("Finished: " + step_name, flush=True)


def print_claude_progress(claude_event):
    # The first event says whether the Blender MCP server connected
    if claude_event["type"] == "system" and claude_event.get("subtype") == "init":
        print("Claude started. MCP servers: " + str(claude_event["mcp_servers"]), flush=True)
    # What Claude says and which Blender tools it uses
    elif claude_event["type"] == "assistant":
        for content_block in claude_event["message"]["content"]:
            if content_block["type"] == "text":
                print("Claude: " + content_block["text"], flush=True)
            elif content_block["type"] == "tool_use":
                print("  -> using " + content_block["name"] + " " + str(content_block["input"])[:150], flush=True)
    # What came back from Blender
    elif claude_event["type"] == "user":
        for content_block in claude_event["message"]["content"]:
            if content_block["type"] == "tool_result":
                result_status = "error" if content_block.get("is_error") else "ok"
                print("  <- " + result_status + " " + str(content_block.get("content"))[:150], flush=True)
    # The final summary of the run
    elif claude_event["type"] == "result":
        print("Claude run ended: " + claude_event["subtype"] + ", took " + str(claude_event["duration_ms"] // 1000) + " seconds", flush=True)


def make_scene_request(render_prompt, total_frames, detailed_blend_path, textured_blend_path):
    return f"""Use the Blender MCP tools to build this scene in the open Blender window, to be rendered with Eevee. You are running non-interactively, do not ask questions.

Render prompt: {render_prompt}

The scene must be exactly {total_frames} frames long at {frames_per_second} fps to match the narration. Ignore any other duration or frame count in the render prompt.

Do part 1 and then part 2. Write your code in a few medium sized steps, not one huge script and not many tiny ones.

Part 1, build the detailed scene:
- First delete every object in the current scene
- Build everything from Blender python code in this part, with correct real world sizes in meters. Do not download anything yet.
- The look is a detailed, realistic 3D scene. It must NOT look blocky or like it is made of basic shapes. No text anywhere.
- Never leave a plain cube, cylinder or sphere as a finished object. Shape the meshes with bmesh or from_pydata, round hard edges with bevel modifiers, and use subdivision surface modifiers and smooth shading on soft shapes.
- People are smooth, continuous bodies with natural human proportions (for example a skin modifier or joined and remeshed parts), with clothing folds, hoods, hats and boots. Vary their height, build, clothing and pose. No visible faces or hands.
- Give buildings, vehicles and props their small parts, such as window frames, door handles, trim, roof units, curbs, bollards, wheels and mirrors
- Name every object clearly as what_where_number, for example person_foreground_01, store_building_main, store_entrance_door, sidewalk_ground, parking_lamp_post_01. Join the parts of one thing into one object or parent them to it.
- Every surface gets a procedural material with color variation, roughness variation and bump
- Light it cinematically with shadows, soft fill light, atmospheric fog or volumetrics, and camera depth of field
- Create the world sky color, lights and one camera, and set it as the scene camera
- Animate with simple smooth movement as the render prompt describes, spread over the whole length from frame 1 to frame {total_frames}, using keyframe_insert. Do not edit f-curves directly.
- If the render prompt says to fade in from black, keyframe scene.view_settings.exposure from -10 up to the normal exposure over the first {frames_per_second} frames
- The scene is {video_width}x{video_height} and has to fit in the memory of a Mac with 16 GB. Reuse mesh data for repeated objects.
- When part 1 is done, save the file to {detailed_blend_path}

Part 2, add Poly Haven models and textures to the scene you just built:
- Use only Poly Haven for downloads, at 1k resolution
- You must download and place real 3D models, not only textures. Search the Poly Haven models for every named object first.
- Where a model is a good match, place it with the same position, rotation and size as the original object, name it after the original with _polyhaven on the end, and hide the original from the viewport and render
- Also add extra Poly Haven models as background details that fit the scene, such as street props, barriers, bins, benches, bare plants and rocks. Place them on the ground without blocking the people or the camera path.
- Reuse mesh data when the same model is placed more than once
- Where there is no good model (likely for people and buildings), keep the detailed original shape and give it a fitting Poly Haven texture. Add Poly Haven textures to the ground and walls.
- Do not change the camera, camera animation, lights or world sky. Do not add an HDRI.
- No text, logos or signs anywhere
- Pack all downloaded files into the blend file with bpy.ops.file.pack_all(), then save the file to {textured_blend_path}
- Do not change the detailed file saved in part 1
- Finish with a short list of the models and textures you used
"""


# Render settings, run inside Blender after it opens the textured file
def make_render_code(total_frames, still_path, video_path):
    # The still frame comes from the middle of the clip (frame 1 may be black because of a fade in)
    still_frame_number = total_frames // 2
    return f"""
import bpy
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 64
scene.eevee.use_raytracing = True
scene.render.resolution_x = {video_width}
scene.render.resolution_y = {video_height}
scene.render.fps = {frames_per_second}
scene.frame_start = 1
scene.frame_end = {total_frames}

# Save one still frame from the middle of the clip
scene.frame_set({still_frame_number})
scene.render.image_settings.media_type = "IMAGE"
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = {still_path!r}
bpy.ops.render.render(write_still=True)
print("Still frame saved to " + {still_path!r}, flush=True)

# Print each frame number as it finishes so we can see the video progress
bpy.app.handlers.render_post.append(lambda rendered_scene, *args: print("Rendered frame " + str(rendered_scene.frame_current) + " of {total_frames}", flush=True))

# Now render the full video
scene.render.image_settings.media_type = "VIDEO"
scene.render.image_settings.file_format = "FFMPEG"
scene.render.ffmpeg.format = "MPEG4"
scene.render.ffmpeg.codec = "H264"
scene.render.ffmpeg.constant_rate_factor = "HIGH"
scene.render.filepath = {video_path!r}
bpy.ops.render.render(animation=True)
"""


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


def render_scene_with_blender(scene_number, scene_text, audio_path, video_path):
    scene_name = "scene_" + str(scene_number)
    detailed_blend_path = renders_folder + "/" + scene_name + "_detailed.blend"
    textured_blend_path = renders_folder + "/" + scene_name + "_textured.blend"
    still_path = renders_folder + "/" + scene_name + "_mcp_still.png"
    # The video is rendered under this name first, so a half finished video is not mistaken for a done one
    unfinished_video_path = renders_folder + "/" + scene_name + "_mcp_rendering.mp4"

    total_frames = get_narration_frame_count(audio_path)

    # Only design the scene with Claude if there is no finished blend file for it yet
    if os.path.exists(textured_blend_path):
        print("Skipping design, " + textured_blend_path + " already exists")
    else:
        render_prompt = re.search(r"Render[ _]prompt:\s*(.*)", scene_text).group(1)
        print("Render prompt: " + render_prompt)
        # Close any leftover Blender first so the new one gets the MCP port
        kill_all_blender_processes()
        open_blender_with_mcp_server()
        run_claude_with_blender(scene_name + " step 1 of 2: building the scene and adding Poly Haven assets", make_scene_request(render_prompt, total_frames, detailed_blend_path, textured_blend_path))
        # Make sure Claude really saved the textured file before rendering it
        if not os.path.exists(textured_blend_path):
            sys.exit(textured_blend_path + " was not saved, stopping")

    # Close Blender so the render gets all the memory
    kill_all_blender_processes()

    # --python-exit-code 1 makes Blender report a failure if the render code has an error
    print("\n========== " + scene_name + " step 2 of 2: rendering with Blender ==========", flush=True)
    subprocess.run([blender_path, "--background", textured_blend_path, "--python-exit-code", "1", "--python-expr", make_render_code(total_frames, still_path, unfinished_video_path)], check=True)
    kill_all_blender_processes()

    # The render succeeded, so give the video its real name
    os.rename(unfinished_video_path, video_path)
    print("Finished rendering " + scene_name + ", video saved to " + video_path)


def make_scene_clip(scene_number, scene_text):
    scene_name = "scene_" + str(scene_number)
    render_video_path = renders_folder + "/" + scene_name + "_mcp.mp4"
    clip_path = clips_folder + "/" + scene_name + ".mp4"

    # Skip scenes whose finished video is already in the animated_narrated_clips folder
    if os.path.exists(clip_path):
        print("Skipping " + scene_name + ", " + clip_path + " already exists")
        return

    # Skip scenes with no narration audio because there is nothing to match the length to
    audio_files = glob.glob(audio_folder + "/" + scene_name + ".*")
    if not audio_files:
        print("Skipping " + scene_name + ", no audio in " + audio_folder)
        return

    # Only use Blender if there is no raw render yet
    if os.path.exists(render_video_path):
        print("Skipping render, " + render_video_path + " already exists")
    else:
        render_scene_with_blender(scene_number, scene_text, audio_files[0], render_video_path)

    # Use a real photo for this scene if one exists, e.g. real_photos/scene_3.jpg
    photo_files = glob.glob(real_photos_folder + "/" + scene_name + ".*")
    photo_path = photo_files[0] if photo_files else None
    # The caption for this scene's real photo
    caption = get_caption(captions_path, scene_number)

    print("Making " + clip_path + (" with real photo" if photo_path else " without real photo"), flush=True)
    make_narrated_clip(render_video_path, audio_files[0], clip_path, photo_path, caption)


# Cut the narrative into scenes
print("Reading " + narrative_path)
narrative_text = open(narrative_path).read()
scene_pieces = re.split(r"^(?:#+ )?Scene #(\d+)", narrative_text, flags=re.MULTILINE)
# The split gives [intro, "1", scene 1 text, "2", scene 2 text, ...]
scenes_by_number = dict(zip(scene_pieces[1::2], scene_pieces[2::2]))

os.makedirs(renders_folder, exist_ok=True)
os.makedirs(clips_folder, exist_ok=True)

# The claude CLI logs in with the token from .env, but it only reads it from a variable named CLAUDE_CODE_OAUTH_TOKEN
load_dotenv()
os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = os.environ["CLAUDE_SHORT_LIVED_TOKEN"]

# Turn the scene names like "scene_7" into numbers, in order (so scene 9 comes before scene 11)
scene_numbers_to_make = sorted(int(scene_name.replace("scene_", "")) for scene_name in render_scenes)

for scene_number in scene_numbers_to_make:
    print("\n########## Scene " + str(scene_number) + " (last is " + str(scene_numbers_to_make[-1]) + ") ##########", flush=True)
    make_scene_clip(scene_number, scenes_by_number[str(scene_number)])

print("\nAll done! Clips saved in " + clips_folder)
