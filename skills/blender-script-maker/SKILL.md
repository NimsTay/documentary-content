---
name: blender-script-maker
description: Takes a docName, a duration and a scene prompt (like a "Render prompt" from a documentary narrative) and writes one native Blender Python script that builds the scene, uses the user's own models from documentary-content/assets/<docName>/horizontal/ and Poly Haven assets, and renders one still picture at the middle frame (or the whole video when run in video mode). Use when the user wants a Blender script or still of a scene without the Blender MCP or Forma.
---

# Blender Script Maker

**Folders:** every `<docName>` folder has a `horizontal/` and a `vertical/` subfolder. Use `vertical/` for the vertical 9:16 mobile version (file names ending in `-mobile`), otherwise `horizontal/`.

Turns one scene prompt into one Blender Python script. The script builds the scene in native Blender. By default it renders a single still at the middle frame. Run in video mode, the same script renders the whole scene as a video. Claude only writes the script. Claude never runs Blender.

## Steps

1. Get the inputs. Ask for any that are missing, one question for each:
   - **docName**: the folder name under `documentary-content/assets/`.
   - **duration**: the scene length in seconds.
   - **scene prompt**: the render prompt. If it starts with "Using the Blender MCP" or "Using Blender", ignore that phrase.
   - **scene name**: if the prompt gives one (like `scene_7`), use it exactly. Otherwise derive a short one (lowercase, underscores) from the prompt yourself. Do not ask for it.
   - **folders**: if the prompt gives an output folder or an assets folder, use those exact paths. Otherwise the output folder is `documentary-content/renders/<docName>/horizontal/` and the assets folder is `documentary-content/assets/<docName>/horizontal/`.
2. List the user's models in the assets folder (recursively). Match them to the objects in the prompt by file name, so a file named `telegraph_key.glb` is used for a telegraph key. Use a matched file instead of building that object. Use only matches that clearly fit.
3. Check `documentary-content/assets/*.fbx` for general Mixamo characters, and `documentary-content/assets/<docName>/horizontal/` for characters and models made for this doc (look there first, they are more specific). Use one for each person that the prompt needs. The template's `place_mixamo_character` joins `assets_folder` and a file name, so in the script set `assets_folder` to the folder the character really is in (absolute path, not `forma_test/assets`). If none fits, build the person from simple lofted shapes.
4. Break the prompt into objects: people, vehicles, buildings, props, ground, sky. Note the layout distances, camera, lens, motion and lighting.
5. Write one script, `<output folder>/<sceneName>.py`. Copy the helper functions from `reference/blender_template.py` instead of writing them again: Poly Haven download, Mixamo placement, materials, camera, lights and the still render. Do not copy the Forma import from it.
6. Do not run Blender or the script. Write the script once, carefully, without test runs.

## Scene length, still and video

- The scene is a video of the given duration at 24 fps. Total frames = `math.ceil(duration × 24)`, frames 1 to total. Keyframe the camera and all motion across the full length.
- The script reads its mode from the arguments after `--` in `sys.argv`:
  - **No arguments (still mode, the default):** render only the middle frame, `round(total frames / 2)`, as a JPEG to `<output folder>/<sceneName>.jpg`.
  - **`video <output path>`:** render frames 1 to total frames to that path. Set `scene.render.image_settings.media_type = "VIDEO"` first, then `file_format = "FFMPEG"`, `ffmpeg.format = "MPEG4"`, `ffmpeg.codec = "H264"`. For a still, set `media_type = "IMAGE"` first, then `file_format = "JPEG"`.
- Print the frame count: right after computing total frames, `print(f"Total frames: {total_frames}")`. In video mode also add a handler so every rendered frame prints its progress as `frame/total`: `bpy.app.handlers.render_post.append(lambda scene, *args: print(f"Rendered frame {scene.frame_current}/{total_frames}"))`.
- Build the whole scene the same way in both modes, so the still matches the video.

## Using the user's assets

- **.glb and .gltf**: import with `bpy.ops.import_scene.gltf`.
- **.obj**: import with `bpy.ops.wm.obj_import`.
- **.blend**: append the objects with `bpy.data.libraries.load(path, link=False)`.
- **.zip**: extract it once with Python's `zipfile` into a folder next to the zip, then import the model file inside. Skip the extraction if that folder already exists.
- **.pfb**: Blender cannot open PFB files. Build that object in Blender instead, and mention the file at the end.
- Use absolute paths for every asset in the script.
- Place each imported object at the position the prompt gives, and scale it to the size in meters from the prompt. Move the model's origin to its base when needed.
- Name every imported object with a prefix such as `prop_`, `car_` or `person_`, so it is easy to find and replace.

## Poly Haven

- For ground, walls, roofs and other surfaces, and for props the user has no file for, search Poly Haven. Use the same helpers as the template: list assets with `https://api.polyhaven.com/assets?t=textures` or `t=models`, match whole words in the asset id, then fetch `https://api.polyhaven.com/files/<id>`.
- Textures: color map (`Diffuse` or `col_01`), `Rough` and `nor_gl`, 1k jpg. Models: `gltf`, `1k`, with the `include` list.
- Send a `User-Agent` header and cache downloads in `<output folder>/polyhaven_cache/`.
- Name every object that Poly Haven might replace with a clear prefix (`lamp_`, `hydrant_`, `bollard_`, `bench_`, `tree_`, `car_`), so the script can find and swap it.
- Surfaces with no Poly Haven match get a procedural noise material.

## Look and camera

- Give the camera a real lens in mm, a height, a start and end position, and a focus point on the named subject. Build the full compound move the prompt describes (push, arc, rise, pan or tilt together) with smooth ease-in and ease-out keyframes, and keyframe any light changes the prompt describes (light strength, color or position over time).
- Light with real sources from the prompt, such as a window, a lamp or a sun, plus soft fill. Use a dark, shadowed palette for a cinematic look, but keep it readable (see "Keep the frame lit enough"). See "Realistic lighting and light rays" below.
- Do not add a world volume node, because it renders the whole frame black. Use a volume on a box object instead (see below).
- Use `BLENDER_EEVEE` for Blender 4.2 and later. Set `scene.render.resolution_x` to 1920, `resolution_y` to 1080 and `resolution_percentage` to 100.
- Black and white or low saturation: add a Hue/Saturation node to every material.

## Realistic lighting and light rays

- **Never fake a light ray with a mesh.** A cone, triangle, plane or box with an emission or transparent material renders as a flat gray shape with hard edges that covers the objects behind it. A visible ray must be real light scattering in air.
- **Make the ray with a real light plus a volume.** Copy `make_air_volume_box` and the EEVEE volume settings from the template. Use a SPOT light (or a SUN light through a window) as the source, and add one large box object (`air_volume_box`) that covers the area the ray crosses. Give it a material with only a Volume output: a Volume Scatter node (density 0.02 to 0.05, anisotropy 0.5 to 0.7 so it glows toward the camera) or a Principled Volume. Set the box to `display_type = "WIRE"` and `visible_shadow = False`. The light then makes its own soft cone, objects like chairs and window bars block it, and the ray fades off by itself.
- **Break up the ray.** Multiply the volume density by a slow Noise Texture (scale about 1 to 2) so the dust looks uneven, and keyframe the noise offset so it drifts. Keep the density low: too high turns the whole room into fog.
- **EEVEE volume settings.** Turn on `scene.eevee.use_volumetric_shadows = True` so bars and objects cut shadows in the ray. Set `scene.eevee.volumetric_tile_size = "2"` and `scene.eevee.volumetric_samples = 64` to avoid banding. Set the light's `volume_factor` to 1.0 or more. These property names differ a little between Blender versions, so set each one only when `hasattr` says it exists.
- **Window light.** Place the light outside the window, far back, with a small `shadow_soft_size` (0.01 to 0.05) for sharp bar shadows, and aim it through the opening. Make the spot cone just wide enough to fit the opening, with a small `spot_blend`.
- **Dust and smoke.** Dust specks are small non-emissive spheres (particles or scattered objects) that only show where the light hits them. Never put a haze mesh over them. Smoke puffs are fine for exhaust or fire.
- **Energy.** Real beams are much brighter than the room. Key the beam at 10 to 100 times the fill strength, keep the fill very low, and leave the world black or dim, so the ray contrasts with the dark.
- **Bounce and falloff.** Keep EEVEE raytracing on so the lit floor and walls bounce a little light. Let lamps and candles use point or spot lights with a warm color and natural falloff, not a bright flat color on a surface.
- **Check the ray's look before finishing.** The ray should be brightest near the source and fade with distance, have soft edges, be cut by occluders, and never look like a solid shape.

## Keep the frame lit enough

Dark and moody must still be readable. A frame that is black with a hint of the subject is a failure. Claude cannot test render, so follow these numbers.

- **Readable subject.** The main subject must clearly show its shape, color and texture. About 15 to 25 percent of the frame must be clearly above black, and the darkest areas should still show a little detail.
- **Dim world, not black.** Use a dim world color with strength 0.01 to 0.05 for night and interior scenes, so shadows keep some detail. Only use strength 0 when the prompt asks for total darkness.
- **Real fill light.** Use an area light of 300 to 1500 W (size 3 to 5 m), or several soft lights. Never use a fill below 100 W. The fill color follows the prompt (cold blue for night, warm for lamps).
- **Rim or kicker light.** Add one small dim light from behind or the side of the hero subject (50 to 200 W spot or area), so its outline stays visible even where the main light does not reach.
- **Beam and key lights must hit the subject.** Do not aim the only light at a narrow strip. Make a window spot cone 15 to 30 degrees wide so it covers the subject and the floor in front of it. A thin slit of light is not enough. Use 3000 to 10000 W for a spot far from the subject.
- **Material brightness floor.** No base color below 0.05 to 0.08 (dark wood, rubber and iron included). Keep roughness varied so highlights catch light. The low saturation node must not also darken the color: lower saturation only, and keep the value.
- **Exposure.** For dark scenes set `scene.view_settings.exposure` to 0.5 to 1.5. Use `AgX` or `Filmic` with a Medium High or Medium contrast look. Keep exposure at 0 for bright scenes.
- **Light the way a cinematographer would:** one clear key, a soft fill, one rim, and some bounce from lit floors and walls (raytracing on). Contrast comes from the difference between lit and shadowed areas, not from a black frame.
- **Final check before saving the script.** Ask: if every light were halved, would the subject still be readable? If not, raise the fill, the rim or the exposure.

## Token costs vs. quality

- **Keep the script short, but never cut the look.** Save tokens with the template helpers, short comments, loops and tuples of data instead of repeated code. Do not save tokens by dropping the things that make the scene cinematic or realistic.
- **Always keep:** real light sources with volume rays where the prompt has a beam, a dark palette with strong contrast, depth of field on the subject, a real lens, the full camera move with eased keyframes, Poly Haven textures and models, the user's own models, bevels and smooth shading, and the low saturation or film look the prompt asks for.
- **Where to spend tokens:** the hero subject, the main light and the camera. Spend few tokens on anything far away, out of focus or in shadow: a simple bevelled shape with a Poly Haven texture is enough there.
- **Where to save tokens:** do not write a helper twice, do not build parts the camera never sees, do not add extra variants or comments that repeat the code, and do not print anything in chat.
- Write the script once, carefully, without test runs. Every new rule in this skill must also be small in the script: one helper call per feature.

## Rules for the script

- Build shapes that look finished: smooth shading, bevels and subdivision on hard shapes. Never leave a plain cube, cylinder or sphere as the final object.
- Use clear material names (`limestone`, `wet_asphalt`, `uniform_wool`, `chrome`) so they are easy to match to textures.
- Keep the code basic and readable, with comments, long descriptive names, no excess error handling, and no multi-line print or simple calls. Keep it short to save tokens.
- Add the run commands at the top of the script: `blender --background --python <sceneName>.py` for the still, and `blender --background --python <sceneName>.py -- video <output path>` for the video.
- No text, letters, numbers, signs or logos. No visible faces unless the prompt names one or two close subjects. No visible hands.

## Output

- Save only the script. Do not print anything in chat, unless a user is present and asked a question.
