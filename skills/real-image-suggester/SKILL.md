---
name: real-image-suggester
description: Takes a documentary narrative made of numbered scenes (Script, Visual prompt, Direction) and produces one table per scene suggesting real Wikimedia Commons images, split into files actually found in Commons searches and search ideas to try. Use when the user pastes scenes and wants real photos or archival images from Wikimedia Commons.
---

# Commons Image Suggester

**Folders:** every `<docName>` folder has a `horizontal/` and a `vertical/` subfolder. Use `vertical/` for the vertical 9:16 mobile version (file names ending in `-mobile`), otherwise `horizontal/`.

## Input

A narrative made of scenes in this format (repeated, e.g. "Scene #31"):

```
Scene #N
* Script: <narration text>
* Visual prompt: <AI image prompt>
* Direction: <motion / pacing notes>
```

## Goal

For every scene, suggest real images from Wikimedia Commons (commons.wikimedia.org) that could replace or supplement the AI visual prompt.

## Steps (do these for each scene)

1. Read the Script and Visual prompt. Pick the real-world subject (for example "Soyuz spacecraft", "Yuri Gagarin", "Vostok 1 capsule").
   - Ignore AI-prompt style words ("crisp photorealistic", "no text", "no faces", mood words).
   - Use the Script for the real facts (names, years, places) so the image matches the narration.
2. Search Commons with the file-namespace API using WebFetch:
   `https://commons.wikimedia.org/w/api.php?action=query&list=search&srnamespace=6&srlimit=10&format=json&srsearch=<url-encoded query>`
   - Try 1-2 queries per scene (a specific one and a broader one).
   - Run the queries one at a time, in order. Do not run searches in the background or in parallel. Wait for each result before sending the next query.
   - If Commons returns HTTP 429 (rate limited), wait before trying again. Do not start more searches while the limit is active.
3. Keep only results that clearly fit the scene. Copy file names EXACTLY as returned (e.g. `File:Soyuz TMA-7.jpg`). Never invent or guess a file name.
4. If fewer than 3 good files were found, fill the remaining slots with search suggestions: Commons search terms, categories (e.g. `Category:Soyuz spacecraft`), or photo types that were not found or not searched.
5. for every real image, indicate its license if available and its attribution anchor tag
## Hard limits

- **Max 3 items per scene in total** (found files + suggestions combined).
- Only mark something as found if it really came back from a Commons search in this run.
- Prefer images with a clear free license; mention the license only if it was visible in the results.

## Output format

json array output in this format. json should be a code block in the md

   "scene N": [
      {
         "script": "script from narrative.txt for this scene",
         "filename": "file name on wiki",
         "search terms": "search terms used to find this photo",
         "license": "license listed in wiki for this photo",
         "attribution": "attribution link provided in the anchor tag to copy. make link clickable to take me to browser",
         "caption": "suggested caption to use under the photo in the video"
      },
      {
      },
      {
      }
   ]

   ---

   Scene N + 1 
   [
      ...
   ]



Rules: if up to 3 files 
- "Suggestions to look for" holds search terms or categories that were not found or not looked up.
- 3 total entries per scene if no found pictures provide suggestions for what could be searched or used as the real photo
- add the divider like --- after each scene json
- if a scene is too abstract or does not need real photos skip it
- for the attribution i want the whole attribution elements wiki provides like: 
 <a href="https://commons.wikimedia.org/wiki/File:Grand_Theft_Auto_IV_GameSpot_launch_(Las_Vegas).jpg">Chris Ainsworth</a>, <a href="https://creativecommons.org/licenses/by-sa/2.0">CC BY-SA 2.0</a>, via Wikimedia Commons


Ask the user for the doc name if it is not known. Save the output md to `documentary-content/inputs/<docName>/horizontal/real_images_suggestions.md`. Do not print anything in chat. Only save the file.

Do not download any photos. Only give the suggestions, file names, links, licenses, attributions and captions.
