---
name: titles-json-maker
description: Asks for a doc name, reads documentary-content/inputs/<docName>/horizontal/narrative.txt and writes titles.json next to it with the video title, section titles, opener stamp, section stamps and closer stamp. Use when the user asks for titles, stamps, transitions or a titles.json for a documentary.
---

# Titles JSON Maker

**Folders:** every `<docName>` folder has a `horizontal/` and a `vertical/` subfolder. Use `vertical/` for the vertical 9:16 mobile version (file names ending in `-mobile`), otherwise `horizontal/`.

## Steps

1. Ask the user for the doc name, unless they already gave it.
2. Read `documentary-content/inputs/<docName>/horizontal/narrative.txt` (or `inputs/<docName>/horizontal/narrative.txt` if already inside documentary-content). If it does not exist, tell the user and list the folders in `inputs/`.
3. The narrative is made of scenes in this format:

```
Scene #N
* Script: "<narration text>"
* Visual prompt: "<image prompt>"
* Direction: "<motion notes>"
```

4. Read every Script and split the story into sections, like chapters in a presentation. Pick the scene number where each new section starts.
5. Write `titles.json` into the same folder as narrative.txt. Do not print anything in chat. Only save the file.

## Output format

```json
{
  "video_title": "The Thirteen Year Wait",
  "scene_titles": {
    "3": "How It Started",
    "10": "The Silence",
    "12": "The Leak"
  },
  "opener_stamp": "13 YEARS",
  "scene_stamps": {
    "3": "13 YEARS AGO",
    "10": "NO NEWS",
    "12": "LEAKED"
  },
  "closer_stamp": "WORTH THE WAIT?"
}
```

The values above are only an example. Write new ones from this narrative.

## Rules

- Use exactly these five keys.
- `video_title`: short and catchy, about 3 to 6 words.
- `scene_titles`: keys are the scene numbers (as strings, in order) where a new section starts. Values are short section names in Title Case. About 6 to 9 sections for 30 scenes.
- `opener_stamp` and `closer_stamp`: 1 to 4 words, all caps.
- `scene_stamps`: use the same scene numbers as `scene_titles`. Values are 1 to 4 words, all caps, and not a repeat of the section name.
- Only use facts, numbers and names that appear in the scripts.
