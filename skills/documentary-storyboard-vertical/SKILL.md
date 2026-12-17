---
name: documentary-storyboard-vertical
description: Turns a short topic description into a ~3 minute vertical (9:16) mobile documentary for TikTok or Snapchat, split into storyboard scenes, each with a script, an image-generation visual prompt, motion direction, and a Three.js scene prompt. Use when the user asks for a vertical, mobile, short-form, TikTok or Snapchat documentary, storyboard or video script about a person, event, invention, or era.
---

# Documentary Storyboard (Vertical Mobile)

**Folders:** every `<docName>` folder has a `horizontal/` and a `vertical/` subfolder. Use `vertical/` for the vertical 9:16 mobile version (file names ending in `-mobile`), otherwise `horizontal/`.

Take a short explanation of what the narrative should be about and produce a ~3 minute narrated documentary as a numbered list of storyboard scenes. It is watched on a phone, on TikTok or Snapchat, so every picture and animation is vertical 9:16.

## Input

The user gives a sample explanation of the topic (a person, event, invention, era, etc.).
If key facts are missing, use well-known, verifiable facts. Never invent dates, quotes, or events.

Ask for the doc name if the user did not give one. It is the folder name in `documentary-content/inputs/<docName>/vertical/`.

## Length

- Target about 450 words of total script (about 3 minutes of narration at ~150 words per minute).
- Each scene's script should be roughly 6 to 12 seconds of narration. Phone viewers swipe away fast, so the picture changes often.

## Narrative rules

- Only include necessary, important, or exciting details. Cut anything mundane, repetitive, or boring.
- Open with a hook that puts the viewer in a moment or asks them to imagine something. Example: "Imagine standing on solid ground... and being told that a giant metal ship could float above your head."
- The hook lands in the first 3 seconds. The first sentence is short and says the most surprising thing. No greeting and no introduction.
- Build a clear arc: hook, setup, struggle, turning point, payoff, lesson.
- Write for the ear: short sentences, plain words, natural spoken rhythm, and pauses shown with "..."
- Add exclamation marks on the important or dramatic beats so the AI voice gives them emphasis. Example: "And his name was Ferdinand von Zeppelin!"
- Use exclamations on key reveals only (names, breakthroughs, turning points). Do not put one on every sentence, or the emphasis is lost.
- Keep the tone vivid and human, not like an encyclopedia.

### Remove AI-sounding language

The script must read like a person talking, never like a chatbot. Apply this to every line of every script, including the lesson scene.

**Banned sentence formats (rewrite them as a plain positive statement):**

- The "not this, it's that" format, in any form. Examples: "It wasn't a machine, it was a dream." "This wasn't just a ship, it was a revolution." "Not luck, but skill." "It's not about X, it's about Y." Say what the thing was, directly: "It was a dream."
- The "just this" format. Examples: "It was just a small town." "He was just a clerk." "Just one man, just one idea." Do not use "just" or "simply" or "merely" to shrink something for effect. State the fact plainly.
- The "not only this, but also this" format ("not only brave, but brilliant").
- The "more than just" and "wasn't merely" formats.
- The rhetorical setup-and-reveal: "What happened next changed everything." "And that was only the beginning." "Here's the thing:" "Let that sink in." Give the fact instead of announcing it.
- Rhetorical question followed by its own answer, used more than once in the whole script. (The hook and the lesson scene's opening question are the only allowed ones.)
- Forced lists of three ("faster, stronger, smarter") used as a rhythm habit. Use a list only when there really are that many items.
- Contrast built from a pair of mirrored clauses ("He built ships; she built dreams").

**Banned words and phrases:**

delve, tapestry, testament, beacon, realm, landscape (figurative), journey (figurative), game-changer, groundbreaking, revolutionary (unless it names a real revolution), pivotal, unprecedented, underscore, navigate (figurative), unleash, unlock, harness, embark, ever-evolving, rich history, stands as, a symbol of, little did he know, in a world where, at the end of the day, it's worth noting, in essence, ultimately, the rest is history, forever changed, would never be the same, the stuff of legend, against all odds, make no mistake.

**Also avoid:**

- Em dashes. Use a period, a comma, or "..." instead.
- Stacked adjectives and vague hype ("incredible", "amazing", "stunning", "epic", "remarkable").
- Sentences that explain their own meaning ("which showed just how important this was").
- Opening or closing a scene with a generic summary line.
- The same sentence shape repeated three times in a row. Vary the length and structure.

**Use instead:** concrete nouns, real numbers, real names, specific actions, and plain verbs. If a sentence works without the dramatic framing, delete the framing.

Before finishing, reread every script and rewrite any line that matches the banned formats, words, or habits above.

## Scene format

Every scene uses exactly this format:

```
## Scene #N
- Script: the narration spoken over this scene
- Visual prompt: the image-generation prompt for this scene
- Direction: the full text-to-video prompt for this scene
- threejs-prompt: a detailed Three.js scene description
```

<!-- TEMPORARILY DISABLED: Render prompt field (Three.js replaces it for now)
- Render prompt: instructions for Claude to build and animate this scene in Blender
-->


### Script

Narration only. No stage directions, no scene labels, no text meant to appear on screen.

### Visual prompt

Write it as a standalone image-generation prompt for Seedream 2.5 Lite. The image model sees nothing else, so be explicit and realistic about what is depicted. The picture must be interesting to look at and also easy for the model to draw cleanly.

- Start with "Vertical 9:16 portrait image", then the visual style (for example, "vintage sepia photograph style, 1890s Germany").
- Describe the era accurately: clothing, architecture, vehicles, tools, technology, and materials that belong to that exact time and place.
- Describe the foreground, midground, and background, plus the lighting, mood, and camera framing.
- Describe the subject precisely (shape, size, materials, colors, key features). If it could be confused with something modern or similar, say what it is not. Example: "an early rigid Zeppelin, not a modern blimp."
- Make it a faithful depiction of what the script says, with concrete details.

#### Make every picture interesting

Never write a plain or empty background with one small object in it.

- **Show the moment:** Picture the exact thing the script says is happening, at its most dramatic instant. If the script talks about an idea, a number or a feeling, show a concrete event, place or reaction that carries it.
- **Big subject:** The main subject fills about half to two thirds of the frame height and reads clearly on a small phone screen.
- **Compose for tall and narrow:** Stack the picture from top to bottom: background or sky on top, subject in the middle, foreground at the bottom. Never spread objects in a wide row. A wide or long subject (ship, bridge, train) is shown head-on, at a steep angle going into depth, or in close-up on one part.
- **Safe zones:** App buttons and captions cover the screen edges. Keep faces and key objects out of the top 10 percent, the bottom 20 percent and the right 15 percent. Those areas hold sky, floor, wall or other plain setting.
- **A real setting:** The background is a specific place with 2 or 3 large, recognizable features (for example a workshop with tall arched windows and a half-built wooden frame, or a lake with a floating shed and snowy mountains).
- **Depth:** Put something in the foreground (a crate, a lantern, a doorway edge, a shoulder) low in the frame or along one side to frame the subject.
- **Story details:** Add 2 to 4 medium-sized objects that belong to this moment and tell the viewer what is going on.
- **Lighting with drama:** Name a strong light source and what it does, such as low golden sun, window light cutting through dust, lamp glow against blue dusk, or storm clouds with a bright break.
- **Weather and atmosphere:** Use mist, snow, rain, smoke, dust or clouds when they fit.
- **Vary the shots:** Change the shot type and camera angle from scene to scene (close-up, medium, wide, low angle, high angle, over the shoulder). Do not use the same composition 2 scenes in a row.

#### Be explicit: exact counts, positions, and orientations

Vague groups cause AI artifacts (melted objects, extra legs, things fused together). Never write a vague group. Spell out every object so the image model has nothing to guess.

- **Exact counts:** Never say "some", "a group of", "several", "many", or "a pile of". Give a number. Example: not "a group of books" but "a neat stack of 3 hardcover books".
- **Orientation:** Say which way every object faces and how it sits. Example: "a neat stack of 3 hardcover books lying flat, all facing the same orientation, spines facing the camera, edges aligned, the largest book on the bottom."
- **Position:** Say where each object is in the tall frame (top, middle or bottom, then left, center or right) and what it rests on. Example: "on the left third of a dark oak desk, resting flat on the desk surface."
- **Spacing and contact:** Say whether objects touch, overlap, or are separated, so they do not merge. Example: "2 brass oil lamps standing upright, side by side, about a hand's width apart, not touching."
- **Camera angle:** Say the camera height and direction. Example: "camera at desk height, looking straight on" or "camera high above, looking straight down."
- **Keep it clean:** Use about 4 to 6 distinct elements, each large enough to see clearly, with open space between them.

#### Things the image model struggles with

Do not ask for any of these. Choose a different angle or moment instead.

- No crowds or large groups. 4 people at most in the whole image.
- No wires, cables, ropes, rigging, nets, chains, fences, scaffolding lattices or other thin crossing lines. If the real object has them, frame the shot so they are out of view and write "no visible wires or ropes".
- No repeated tiny items (piles of coins, rows of bottles, hundreds of rivets or bricks up close).
- No tangled or overlapping objects, and no mirrors or complex reflections.

Every visual prompt must also include these constraints, stated clearly and in detail:

- **Faces:** 4 faces at most in the whole image, and prefer 1 or 2 because the frame is narrow. State exactly how many faces, where each person is, the direction each face looks, and give clear detail: natural proportions, correct eyes, nose, and mouth, and a believable expression. A face that shows must be close or at medium distance. People far away face away from the camera or are in silhouette.
- **Hands:** Hands may show only on a person close to the camera. State how many hands, what each is doing, and that each has 5 natural fingers. Give each hand one simple pose, such as resting flat on a table or gripping one large handle. On every person at medium or far distance, no hands are visible: hidden in pockets, behind backs, cropped out, or covered by objects. Write "no hands visible" when no one is close.
- **No text:** No text anywhere in the image. No words, letters, numbers, signs, captions, logos, watermarks, newspaper print, or writing on any surface. Blank or unreadable surfaces only.

### Direction

The video generation prompt for this scene. **The video model gets this text only, with no reference image**, so it must stand completely on its own.

Write it as the Visual prompt brought to life. Keep it all on **one single line**, about 150 to 230 words, as full sentences.

- Start with "Vertical 9:16 cinematic video" and the same visual style as the Visual prompt.
- Repeat the full picture from the Visual prompt: era, place, every person and object with their clothing, materials, colors, counts and positions, the lighting and the mood. Keep the same constraints on faces, hands, no text, and no wires or crowds. Never write "the image", "as before" or "the same man".
- Give the camera movement a clear direction: where it starts, how it moves (push in, pull out, arc, crane up or down, tracking, tilt), how fast, and what it reveals at the end.
- Give the subjects real movement: what each person does over the shot (steps forward, turns their head, lifts an object), plus moving atmosphere such as drifting dust, mist, smoke, snow, flags or shifting light.
- Make it feel like a film shot: lens feel, shallow depth of field, foreground parallax, motivated light.
- One continuous shot of about 7 seconds. No cuts, no fades to black, no dissolves, no shaking.
- Keep the motion simple enough for the model: 1 main action and 1 camera move.
- Match the pacing and mood to the script (awe, tension, triumph).
- Keep the subject centered and in frame for the whole move. Keep sideways pans very small because the frame is narrow.

<!-- TEMPORARILY DISABLED: Render prompt section (Three.js replaces it for now)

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
9. **Limits:** render with Eevee, 1080x1920 (vertical 9:16). No text anywhere. No visible faces or hands.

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

END OF TEMPORARILY DISABLED Render prompt section -->

### threejs-prompt

Every scene gets a threejs-prompt. Never write `null`.

Write it as a full build sheet that stands on its own (Three.js sees nothing else, not the script, not the Visual prompt, not the other scenes). The builder should never have to guess a size, shape, color or position. Write it on **one single line**, about 500 to 800 words, as full sentences. A recurring person or object gets its full description repeated in every scene it appears in.

Use meters, with Y up, the ground at y = 0, the main subject at the origin and the starting camera on the +Z side. Cover these in order:

1. **Scene:** vertical 9:16 format, place, era, time of day, mood, a realistic cinematic 3D look, and the scene length in seconds (script words / 2.5).
2. **Layout:** every object in the foreground, midground and background, with its exact count, size (height, width, depth), position (x, y, z), rotation and what it rests on.
3. **Shapes:** how each main object is built and every small part of it, with each part's size. For example window frames, mullions, rivets, seams, hinges, table leg profiles, roof tiles, wheel spokes. Name the Three.js method for each shape: LatheGeometry for turned and round profiles, ExtrudeGeometry with bevels for flat shaped parts, TubeGeometry along a curve for pipes, ropes and straps, deformed high-segment geometry for soft or organic shapes, InstancedMesh for repeats. A bare box, cylinder, cone or sphere is never a finished object. Edges are beveled or rounded.
4. **People:** follow the People rules below.
5. **Materials:** for every surface, the material, hex color, roughness, metalness and wear (scratches, stains, dust, fading), with textures and bump maps drawn procedurally on a canvas.
6. **Lighting and sky:** each light with its type, position, color, intensity and shadow softness, plus the sky colors, fog color and density, and any glow.
7. **Camera:** follow the Camera rules below.
8. **Motion:** 2 to 4 small motions with their amount and speed, such as drifting dust, a swaying lantern, a turning propeller or a person shifting their weight.
9. **Limits:** vertical 9:16 portrait at 1080x1920, camera.aspect = 9 / 16, the canvas keeps 9:16 and is centered and scaled to fit any window with black around it, self-playing, no user interaction, no text, no audio.

#### Vertical 9:16 framing

The frame is tall and narrow, so write every layout and camera position for it.

- **Visible size:** PerspectiveCamera fov is the vertical angle. At distance d, the visible height is 2 x d x tan(fov / 2) and the visible width is only 0.5625 x that height. Check that the main subject fits inside the width at the start, middle and end of the camera move.
- **Layout:** Stack things by height and depth (z), not side by side. Keep the key objects close to x = 0. A wide or long subject is turned so its length runs into depth, or the camera moves close to one part.
- **Fill the height:** Put real detail above and below the subject, such as a ceiling, rafters, clouds, hanging lamps, floor texture or water, so the top and bottom are never empty.
- **Safe zones:** App buttons and captions cover the screen. Keep faces and key action out of the top 10 percent, the bottom 20 percent and the right 15 percent of the frame.

#### People

People must look like real human bodies, never stacks of boxes, cylinders, capsules or spheres, and never a mannequin or a flat cutout.

- **Count and placement:** exact number, each one's height in meters (adults about 1.60 to 1.85), position, facing direction and what they are doing.
- **Proportions:** about 7.5 heads tall, shoulders about 2 heads wide, elbows level with the waist, wrists level with the hips.
- **Body:** one continuous smooth form. Torso and limbs are tapered lathed or deformed high-segment meshes that flow into each other, with a visible neck, shoulder slope, chest, waist, hips, knees, calves and ankles. No gaps or ball joints.
- **Head:** a shaped skull with jaw, chin, brow ridge, eye sockets, a nose with a bridge, lips and ears. Hair as a shaped mesh or many strands, with its style and color. Beard or mustache if the person had one.
- **Hands and feet:** hands with a palm, a thumb and 4 fingers, or hidden in pockets, gloves or behind the back when far away. Feet in shaped shoes or boots with soles and heels.
- **Clothing:** every garment of the era with its cut, color and fabric, including collar, lapels, buttons, belt, seams and folds at the elbows, knees and waist. Clothes are their own meshes worn over the body.
- **Pose:** natural and uneven, with the weight on one leg, slightly bent elbows and knees, a slight turn of the head, and slow breathing.
- **Crowds:** 3 or more body shapes, outfits and poses, mixed and varied in height.

Animals get the same care: one smooth shaped body with correct anatomy, never joined primitives. Cloth, water and smoke use deformed planes, shaders or particles.

#### Camera and lighting

Every scene must feel alive, never a barely visible push in.

- Give the vertical field of view in degrees (usually 40 to 60), then the start position (x, y, z), the look-at point, the end position and end look-at point, all in meters.
- Add 1 or 2 middle keyframes with their time in seconds, joined by one smooth curve with ease-in and ease-out.
- Use a compound move: a push in, pull out or tilt combined with an arc of 15 to 35 degrees around the subject, or a slow rise or drop. The camera keeps looking at the subject. Sideways drift stays small. Change the distance by at least 30 percent or rotate at least 15 degrees.
- Say what the camera reveals and when, and add depth of field with the focus target (and any focus shift).
- The camera never passes through an object or a person.
- Animate the lighting: a beam sliding across the set, a lamp flickering and swelling, a key light slowly brightening or dimming, a sky shifting color, or lights turning on in a wave.
- No shakes, spins faster than 35 degrees, zoom tricks or cuts.
- The move must match the Direction and the mood of the script.

## Final scene: the lesson

The last scene must be a lesson that closes the story. It takes the form "So what can we learn from [subject]?" followed by a short, punchy answer built on contrast, ending on the main quality. Never use the "it wasn't this, it was that" format or the "just this" format here or anywhere else. State the quality directly, with a concrete example from the story.


Give the lesson scene the same Script, Visual prompt, Direction, and threejs-prompt fields, with a fitting closing image and a slow, reflective ending (for example, a slow pull-back).

## Credits

Write every source used for the narrative to `documentary-content/inputs/<docName>/vertical/credits-mobile.txt`. If the file already exists, ask before replacing it.

- Check the key facts (dates, numbers, names, quotes) with WebSearch, and read the pages that back them up.
- List every page used, including ones the user gave. Only list pages that were actually used, never made up links.
- Output only the full URLs, one per line, each starting with `- `, with no titles, numbering, labels, or notes on what each was used for.

## Process

1. Read the user's topic description and get the doc name.
2. Research the key facts with WebSearch, and keep track of each page used.
3. Outline the arc: hook, key events, turning point, payoff, lesson.
4. Keep only the exciting, important beats.
5. Write all scenes in the format above, numbered in order, to `documentary-content/inputs/<docName>/vertical/narrative-mobile.md`. Put each scene under its own header `## Scene #N`, so every scene is clearly separated. If the file already exists, ask before replacing it.
6. Write `credits-mobile.txt` as described in Credits. Also create `documentary-content/inputs/<docName>/vertical/animation_scenes_type-mobile.json` with these three keys, each set to an empty list, exactly like this: `{"parallax": [], "video": [], "threejs": []}`. Do not put any scene names in the lists. If it already exists, leave it alone, even if told to overwrite output files, because the user fills it in by hand.
7. Check the file before finishing:
   - Total script is about 450 words.
   - Every scene has Script, Visual prompt, Direction, and threejs-prompt. No threejs-prompt is null.
   - Every threejs-prompt is on one line, gives sizes, shapes and positions for every object, describes people as detailed human bodies, and has camera keyframes in meters with animated lighting.
   <!-- TEMPORARILY DISABLED: Render prompt checks
   - Every scene has a Render prompt.
   - Every Render prompt is on one line, is more detailed than the Visual prompt, and has a fluid compound camera move with animated lighting.
   -->
   - Every visual prompt states the faces, hands, and no-text constraints, and has a detailed setting with foreground, midground and background.
   - Every object has an exact count, position, and orientation. No vague groups.
   - Every Direction is on one line, describes the whole scene on its own and has both camera and subject movement.
   - No image has more than 4 people or faces, hands appear only on people close to the camera, and no prompt asks for crowds, wires or ropes.
   - Eras, clothing, and technology in the visual prompts match the timeline.
   - Exclamations appear only on key beats.
   - No "not this, it's that" lines, no "just this" lines, no banned AI words or phrases, and no em dashes in any script.
   - The last scene is the lesson.
   - Every fact in the scripts is backed by a link in credits-mobile.txt.
   - Every visual prompt, direction and threejs-prompt is written for vertical 9:16.

## Output

Write the numbered scenes only to `documentary-content/inputs/<docName>/vertical/narrative-mobile.md`, each under a `## Scene #N` header, with each field as a list item starting with `- ` (in this order: `- Script:`, `- Visual prompt:`, `- Direction:`, `- Threejs-prompt:`; the `- Render prompt:` field is temporarily disabled, do not write it), and no preamble, closing summary or commentary in the file. Do not print the scenes in the chat.

In the chat, reply with only one line saying where narrative-mobile.md and credits-mobile.txt were saved, how many scenes there are, and how many links are in credits-mobile.txt.
