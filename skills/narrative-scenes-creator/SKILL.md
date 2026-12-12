---
name: documentary-storyboard
description: Turns a short topic description into a ~10 minute documentary narrative split into storyboard scenes, each with a script, an image-generation visual prompt, motion direction, and a Blender render prompt. Use when the user asks for a documentary narrative, storyboard, scene breakdown, or video script about a person, event, invention, or era.
---

# Documentary Storyboard

**Folders:** every `<docName>` folder has a `horizontal/` and a `vertical/` subfolder. Use `vertical/` for the vertical 9:16 mobile version (file names ending in `-mobile`), otherwise `horizontal/`.

Take a short explanation of what the narrative should be about and produce a ~10 minute narrated documentary as a numbered list of storyboard scenes. 

## Input

The user gives a sample explanation of the topic (a person, event, invention, era, etc.).
If key facts are missing, use well-known, verifiable facts. Never invent dates, quotes, or events.

Ask for the doc name if the user did not give one. It is the folder name in `documentary-content/inputs/<docName>/horizontal/`.

## Length

- Target about 1,500 words of total script (about 10 minutes of narration at ~150 words per minute).
- Each scene's script should be roughly 9 to 18 seconds of narration.

## Narrative rules

- Only include necessary, important, or exciting details. Cut anything mundane, repetitive, or boring.
- Open with a hook that puts the viewer in a moment or asks them to imagine something. Example: "Imagine standing on solid ground... and being told that a giant metal ship could float above your head."
- Build a clear arc: hook, setup, struggle, turning point, payoff, lesson.
- Write for the ear: short sentences, plain words, natural spoken rhythm, and pauses shown with "..."
- Add exclamation marks on the important or dramatic beats so the AI voice gives them emphasis. Example: "And his name was Ferdinand von Zeppelin!"
- Use exclamations on key reveals only (names, breakthroughs, turning points). Do not put one on every sentence, or the emphasis is lost.
- Keep the tone vivid and human, not like an encyclopedia.

## Scene format

Every scene uses exactly this format:

```
## Scene #N
- Script: the narration spoken over this scene
- Visual prompt: the image-generation prompt for this scene
- Direction: The ai video generation prompt for motion 
- Render prompt: instructions for Claude to build and animate this scene in Blender
```

### Script

Narration only. No stage directions, no scene labels, no text meant to appear on screen.

### Visual prompt

Write it as a standalone image-generation prompt. The image model sees nothing else, so be explicit and realistic about what is depicted.

- Start with the visual style (for example, "vintage sepia photograph style, 1890s Germany").
- Describe the era accurately: clothing, architecture, vehicles, tools, technology, and materials that belong to that exact time and place.
- Describe the foreground, midground, and background, plus the lighting, mood, and camera framing.
- Describe the subject precisely (shape, size, materials, colors, key features). If it could be confused with something modern or similar, say what it is not. Example: "an early rigid Zeppelin, not a modern blimp."
- Make it a faithful depiction of what the script says, with concrete details.

#### Be explicit: exact counts, positions, and orientations

Vague groups cause AI artifacts (melted objects, extra legs, things fused together). Never write a vague group. Spell out every object so the image model has nothing to guess.

- **Exact counts:** Never say "some", "a group of", "several", "many", or "a pile of". Give a number. Example: not "a group of books" but "a neat stack of 3 hardcover books".
- **Orientation:** Say which way every object faces and how it sits. Example: "a neat stack of 3 hardcover books lying flat, all facing the same orientation, spines facing the camera, edges aligned, the largest book on the bottom."
- **Position:** Say where each object is in the frame and what it rests on. Example: "on the left third of a dark oak desk, resting flat on the desk surface."
- **Spacing and contact:** Say whether objects touch, overlap, or are separated, so they do not merge. Example: "2 brass oil lamps standing upright, side by side, about a hand's width apart, not touching."
- **Camera angle:** Say the camera height and direction. Example: "camera at desk height, looking straight on" or "camera high above, looking straight down."
- **Simple scenes:** Keep the number of distinct objects small, around 5 or fewer main objects. Fewer, clearly described objects look more real than crowded scenes.
- **People in the distance:** If people are needed, give the exact number, where they stand, and which way they face. Example: "2 men standing 20 meters away, both facing away from the camera toward the airship, arms down at their sides, hands hidden in coat pockets."

Every visual prompt must also include these constraints, stated clearly and in detail:

- **No hands, ever:** No hands or fingers anywhere in the image. Compose every shot so hands are fully out of view: hidden in pockets, behind backs, cropped out of frame, covered by sleeves or objects, or the person is too far away to show them. Never show a hand holding, touching, or pointing at anything. Show objects on their own, resting on surfaces, instead of being held. Always write the line "no hands or fingers visible anywhere in the image."
- **Faces only for a close main subject:** Faces are allowed only when there are 1 or 2 main subjects close to the camera, shot in a realistic photographic style (for example, "realistic photograph, 85mm lens, shallow depth of field"). In that case, state exactly how many faces, the direction each face looks, and give clear detail: natural proportions, correct eyes, nose, and mouth, and a believable expression. In every other shot, show no faces: use backs of people, silhouettes, figures far away facing away from the camera, objects, and landscapes, and write "no visible faces."
- **No text:** No text anywhere in the image. No words, letters, numbers, signs, captions, logos, watermarks, newspaper print, or writing on any surface. Blank or unreadable surfaces only.

### Direction

Director notes for animating the still image into motion:

- Camera move: push in, pull out, pan, tilt, or slow drift.
- Pacing: slow, tense, sweeping, quick.
- Transitions: fade in from black, cut, dissolve.
- Say where the motion starts, where it ends, and what it reveals.
- Match the mood to the script (awe, tension, triumph).

### Render prompt

A more detailed version of the Visual prompt, written as instructions for Claude to design the scene in Blender. Claude sees nothing else, so it must stand on its own.

Write it all on **one single line** (the scripts read one line per field). Do not use the words "Visual prompt:", "Script:" or "Direction:" inside it.

Start with "Using Blender, build..." and cover these in order, as full sentences:

1. **Scene:** the place, era, time of day and mood, plus the overall realistic 3D look.
2. **Layout:** every object in the foreground, midground and background, with exact counts, sizes in meters, positions (left, right, distance from the camera), which way each faces and what it rests on.
3. **Modeling:** the shape of each main object and its small parts (for example window frames, rivets, trim, straps). Shaped and beveled meshes with smooth soft surfaces, never a plain cube, cylinder or sphere as a finished object.
4. **Materials:** for every surface, the material, color, roughness and wear (for example scratched brass, wet cobblestone, woven wool).
5. **Lighting:** each light with its direction, color and strength, plus the world sky color, shadows and any fog.
6. **Camera:** height, starting position, what it looks at, lens in mm and depth of field.
7. **Motion:** one fluid compound camera move with animated lighting (see below) and 1 or 2 small object motions, such as drifting fog or a swinging lantern.
8. **Extra assets:** which background props and textures can come from Poly Haven.
9. **Limits:** render with Eevee, 1920x1080. No text anywhere. No visible faces or hands.

#### Cinematic, fluid camera and lighting

Every scene must feel alive, never a barely visible push in. Combine moves and animate the light:

- Use a compound camera move: a push in, pull out, pan or tilt combined with an arc or orbit of 15 to 35 degrees, a slow rise or drop of 0.2 to 2 meters, or a sideways drift. Make the distance change large enough to see (at least 30 percent closer or farther, or at least 15 degrees of rotation).
- Give the start and end position and say the move uses smooth ease-in and ease-out, for example "push in from 4 meters to 2.5 meters away while arcing 25 degrees to the right and rising from 1.1 to 1.4 meters high, with smooth ease-in and ease-out".
- Animate the lighting over the scene: a beam or sunbeam sliding across the set, a lamp flickering and swelling, a key light slowly brightening or dimming, a sky shifting color, lights turning on in a wave, or focus shifting from one object to another.
- Add 1 or 2 small object motions as well, such as drifting fog, dust, steam, snow or a spinning rotor.
- No shakes, handheld motion, spins faster than 35 degrees, zoom tricks or cuts.
- The move must match the Direction and the mood of the script.

#### People

Blender cannot make convincing faces, so even if the Visual prompt shows a face, the Render prompt shows that person from behind, in silhouette or far away.

## Final scene: the lesson

The last scene must be a lesson that closes the story. It takes the form "So what can we learn from [subject]?" followed by a short, punchy answer built on contrast, ending on the main quality. dont use the typical ai format of it was not this or this, it was this


Give the lesson scene the same Script, Visual prompt, Direction, and Render prompt fields, with a fitting closing image and a slow, reflective ending (for example, a slow pull-back and a fade to black).

## Credits

Write every source used for the narrative to `documentary-content/inputs/<docName>/horizontal/credits.txt`. If the file already exists, ask before replacing it.

- Check the key facts (dates, numbers, names, quotes) with WebSearch, and read the pages that back them up.
- List every page used, including ones the user gave. Only list pages that were actually used, never made up links.
- Output only the full URLs, one per line, with no titles, numbering, labels, or notes on what each was used for.

## Process

1. Read the user's topic description and get the doc name.
2. Research the key facts with WebSearch, and keep track of each page used.
3. Outline the arc: hook, key events, turning point, payoff, lesson.
4. Keep only the exciting, important beats.
5. Write all scenes in the format above, numbered in order, to `documentary-content/inputs/<docName>/horizontal/narrative.md`. Put each scene under its own header `## Scene #N`, so every scene is clearly separated. If the file already exists, ask before replacing it.
6. Write `credits.txt` as described in Credits. Also create `documentary-content/inputs/<docName>/horizontal/animation_scenes_type.json` with these three keys, each set to an empty list, exactly like this: `{"parallax": [], "video": [], "render": []}`. Do not put any scene names in the lists. If it already exists, leave it alone, even if told to overwrite output files, because the user fills it in by hand.
7. Check the file before finishing:
   - Total script is about 1,500 words.
   - Every scene has Script, Visual prompt, Direction, and Render prompt.
   - Every Render prompt is on one line, is more detailed than the Visual prompt, and has a fluid compound camera move with animated lighting.
   - Every visual prompt states the no-hands, faces, and no-text constraints.
   - Every object has an exact count, position, and orientation. No vague groups.
   - Faces only appear when there are 1 or 2 main subjects close to the camera in a realistic photographic style.
   - Eras, clothing, and technology in the visual prompts match the timeline.
   - Exclamations appear only on key beats.
   - The last scene is the lesson.
   - Every fact in the scripts is backed by a link in credits.txt.

## Output

Write the numbered scenes only to `documentary-content/inputs/<docName>/horizontal/narrative.md`, each under a `## Scene #N` header, with each field as a list item starting with `- ` (in this order: `- Script:`, `- Visual prompt:`, `- Direction:`, `- Render prompt:`), and no preamble, closing summary or commentary in the file. Do not print the scenes in the chat.

In the chat, reply with only one line saying where narrative.md and credits.txt were saved, how many scenes there are, and how many links are in credits.txt.
