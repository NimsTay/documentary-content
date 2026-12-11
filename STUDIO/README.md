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

## Modules (in order)

1. Storyboard: doc name + story description -> `/documentary-storyboard` -> `inputs/<doc>/narrative.md`
2. Parallel skills: `/real-image-suggester`, `/youtube-thumbnail-prompt`, `/titles-json-maker`, `/model_lookup_suggester`
3. Skill outputs rendered as markdown
4. Scene images (`image_generator.py`) with a lightbox
5. Animation type per scene -> `inputs/<doc>/animation_scenes_type.json` (must be saved before the next steps unlock)
6. Focal points -> `inputs/<doc>/focal_coords.json` (same format as `image_coords_extractor.py`)
7. Narration audio (`narration_voice_generator.py`) with a scene by scene player
8. Real photos: keep one suggestion, paste your own, or remove the scene. Keeps only the chosen entry in
   `real_images_suggestions.md` and downloads the photo to `images/<doc>/real_photos/scene_N.<ext>`
9. Three.js clips (`threejs_scene_renderer.py`)
10. Parallax clips (`animate_parallax.py`)
11. Krea clips (`animate_krea.py`)
12. Final video (`final_video_generator.py`) -> `videos/<doc>/final_video.mp4`, unlocks when every scene has a clip
13. YouTube description (`/youtube-description-maker`) -> `inputs/<doc>/description.txt`, unlocks after the final video

Clips are shown from `videos/<doc>/animated_narrated_clips/`, filtered by the animator picked for each scene.
