# video-studio

A web interface for the documentary pipeline in `src/orchestrator.py`. It runs the same claude skill commands and python
scripts (same prompts, same arguments, from the documentary-content folder) — it only replaces the terminal prompts and the
tkinter focal point window with web modules. It sits next to documentary-content inside documentary_app.

## Run

```
cd video-studio
npm install
npm start
```

Then open http://localhost:5173

- `server.js` (port 4000) runs the steps and serves the files in documentary-content.
- python is `../venv/bin/python` by default, change it with `PYTHON_PATH=/path/to/python npm start`.
- the claude token is read from `../.env` (`CLAUDE_SHORT_LIVED_TOKEN`), same as the orchestrator.

## Horizontal and Vertical pages

The switch at the top opens one of two pages, each with its own Studio steps and Real photos:

- **Horizontal**: 16:9, about 10 minutes. File names stay as they always were.
- **Vertical**: 9:16 for phones, about 3 minutes. It uses `/documentary-storyboard-vertical` and the same folders, but every
  input and output file name ends with `-mobile` (`narrative-mobile.md`, `scene_1-mobile.png`, `final_video-mobile.mp4`).

Every script in `src/` takes `--orientation horizontal` (used when left out) or `--orientation vertical`, see `src/orientation_settings.py`.

## Studio steps (in order)

1. Storyboard: doc name + story description -> `/documentary-storyboard` -> `inputs/<doc>/narrative.md`
2. Parallel skills: `/real-image-suggester`, `/youtube-thumbnail-prompt`, `/titles-json-maker`, `/model_lookup_suggester`
3. Skill outputs rendered as markdown
4. Scene images (`image_generator.py`) with a lightbox
5. Narration audio (`narration_voice_generator.py`) with a scene by scene player
6. Three.js animations (`threejs_html_maker.py`): `/threejs-animation-maker` for every scene with a Threejs-prompt, as long as its narration -> `threejs_animations/<doc>/scene_N.html`
7. Animation type per scene, picked while looking at the scene image and its Three.js animation -> `inputs/<doc>/animation_scenes_type.json` (must be saved before the next steps unlock)
8. Focal points -> `inputs/<doc>/focal_coords.json` (same format as `image_coords_extractor.py`)
9. Three.js clips (`threejs_scene_renderer.py`): records the scenes picked as threejs and adds photo, fade and narration
10. Parallax clips (`animate_parallax.py`)
11. Krea clips (`animate_krea.py`)
12. Final video (`final_video_generator.py`) -> `videos/<doc>/final_video.mp4`, unlocks when every scene has a clip
13. YouTube description (`/youtube-description-maker`) -> `inputs/<doc>/description.txt`, unlocks after the final video

Clips are shown from `videos/<doc>/animated_narrated_clips/`, filtered by the animator picked for each scene.

## Real photos

Keep one suggestion, paste your own, or remove the scene. Keeps only the chosen entry in `real_images_suggestions.md` and
downloads the photo to `images/<doc>/real_photos/scene_N.<ext>`. Opens once the real image suggestions exist.
