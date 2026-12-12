---
name: youtube-thumbnail-prompt
description: Asks for a doc name, reads documentary-content/inputs/<docName>/horizontal/narrative.txt and writes thumbnail-prompt.txt next to it with one image-generation prompt for a high-click-through YouTube thumbnail, including 6 or fewer words of on-image text. Use when the user asks for a thumbnail, thumbnail prompt, or thumbnail idea for their video.
---

# YouTube Thumbnail Prompt

**Folders:** every `<docName>` folder has a `horizontal/` and a `vertical/` subfolder. Use `vertical/` for the vertical 9:16 mobile version (file names ending in `-mobile`), otherwise `horizontal/`.

Turn the user's `narrative.txt` into a single image-generation prompt for a YouTube thumbnail that grabs attention and follows current viral trends.

## Steps

1. Ask the user for the doc name, unless they already gave it. Read `documentary-content/inputs/<docName>/horizontal/narrative.txt` (or `inputs/<docName>/horizontal/narrative.txt` if already inside documentary-content). If it does not exist, tell the user and list the folders in `inputs/`.
2. Find the story's core:
   - The main subject (person, event, object, place)
   - The most dramatic, surprising, or emotional moment
   - The one question or promise a viewer would want answered
3. Search the web (WebSearch) for current YouTube thumbnail trends, using queries like:
   - "viral YouTube thumbnail trends this month"
   - "YouTube thumbnail design trends [current year]"
   - "best performing documentary thumbnails"

   Pick 2-3 trends that fit this video's topic. Do not force a trend that clashes with the subject.
4. Pick the thumbnail text (see rules below).
5. Write the prompt (see template below).
6. Write the result, in the format at the bottom, to `documentary-content/inputs/<docName>/horizontal/thumbnail-prompt.txt` (the same folder as narrative.txt). Do not print anything in chat. Only save the file, and do not show the picked text, the image prompt or the file path in the reply.

## Thumbnail text rules

- 6 words maximum. 3-4 is better.
- It can be the title, a hook, a question, a shocking claim, or a number.
- It must create curiosity. Do not just restate the title.
- Use ALL CAPS, short punchy words, and no punctuation clutter.
- Do not spoil the ending.
- Offer 3 text options and mark one as the pick.

## Font style

- Use a huge, extra-bold, condensed viral clickbait font (Impact style) that fills about a third of the frame.
- Never make the text white. Use a loud color such as bright yellow, red or orange, picked to contrast with the background.
- Add a thick black outline and a hard drop shadow.

## Border

Every thumbnail gets this border, worded like this in the prompt:

"framed by a playful hand-drawn border of mid-century modern and Bauhaus doodles, bold geometric shapes, arcs, starbursts and squiggles in rich, colorful retro tones"

- The doodles stay on the outer edge and never cover the face or the text.
- The border is the only illustrated part. Everything inside it stays a real photograph.

## What makes a thumbnail click

Work as many of these into the prompt as fit:

- **One clear focal point.** One subject, with no clutter.
- **Big emotion.** An exaggerated face (shock, fear, awe) or a dramatic moment.
- **High contrast and saturation.** The subject should pop from the background.
- **Rule of thirds.** The subject sits on one side and the text on the other.
- **Readable at small size.** Bold, thick text that works at phone size.
- **Curiosity gap.** The image shows something that makes the viewer ask "what happened?"
- **Visual cues.** A glowing outline, an arrow, a circle, or a before/after split.
- **Text and image work together.** The text adds context the image alone does not give.

## Prompt template

Fill this in as one paragraph:

```
Photorealistic photograph for a YouTube thumbnail, 16:9, 1280x720, shot on a full-frame camera with a [35mm/50mm/85mm] lens at f/1.8, real people in a real place. [main subject doing something dramatic], [facial expression or emotion], [setting/background], [lighting from a real source in the scene, e.g. a TV glow, a window, a street lamp], [color palette with high contrast], [trend 1], [trend 2], natural skin texture with visible pores, realistic hair strands, real fabric texture, slight film grain, shallow depth of field, huge text reading "[THUMBNAIL TEXT]" in an extra-bold condensed viral clickbait font, [loud non-white color] with a thick black outline and hard drop shadow, placed [position], [camera angle/composition], sharp focus on the face, documentary photography style, framed by a playful hand-drawn border of mid-century modern and Bauhaus doodles, bold geometric shapes, arcs, starbursts and squiggles in rich, colorful retro tones
```

Always give this negative prompt under the image prompt:

```
anime, cartoon, manga, cel shading, 3d render, cgi, digital painting, plastic skin, airbrushed, white text
```

## Appended style text

After the paragraph, always append this text to the image prompt, word for word, in the same code block. Never change, shorten or reword it:

```
A documentary-style dossier collage. The central subject is cut out as a crumpled white paper silhouette with a thick, slightly uneven paper border that has creased fibers and soft drop shadows. The subject's photo inside the cutout is a coarse halftone dot pattern, so it looks printed on newsprint, with a faint colored tint. The cutout sits on a weathered, cracked plaster wall in burnt orange and amber with grungy, mottled paint stains. Over the background and partly across the subject, overlay a grid of torn paper tiles with ragged white deckled edges, as in a ripped-and-reassembled print. Some tiles sit slightly offset or rotated and reveal the layer beneath. In purple and violet tones, add an abstract layer: large soft gradient blobs, overlapping geometric shapes, ink-bleed washes and loose brush strokes. These shapes blend into the torn tiles and the wall texture. The subject's cutout stays the sharp focal point.  a typewriter-style caption, a taped corner and small redaction bars. Use a slight fine film-grain overlay, with a slightly faded vintage print look and a bold, contrasty editorial composition. The subject is centered, with negative space on one side for a title.
```

## Keep it photorealistic

- The image must look like a real photograph, never anime, cartoon, 3D render or digital painting. The doodle border is the one exception.
- Put "Photorealistic photograph" and the camera and lens first. Image generators give the first words the most weight.
- Do not use words that push toward illustration: "ultra detailed", "highly saturated", "cinematic", "epic", "vibrant", "neon outline", "glowing aura".
- Every light needs a real source in the scene (a TV, a window, a lamp, a sunset). No floating glows or rim light from nowhere.
- Describe real textures: skin pores, hair strands, fabric, film grain.
- Glowing effects like a split crack or a circle are fine, but call them "glowing", not "neon", and keep them to one.

## Output format

Write this into `thumbnail-prompt.txt` as plain text:

**Core hook:** one sentence on what the thumbnail sells.

**Trends used:** a short list of the trends and why each fits.

**Text options:** 3 options (6 words or fewer each), with the pick marked.

**Image prompt:** the final prompt, followed by the appended style text word for word, in a code block, ready to paste into an image generator.

**Negative prompt:** the negative prompt above in its own code block.

**Tip:** one line suggesting an A/B variant (a different text or expression) to test.

## Don't

- Use more than 6 words of on-image text.
- Put small text, logos, or fine detail in the image.
- Make the image look like anime, a cartoon, a 3D render or a painting (apart from the doodle border).
- Use white for the thumbnail text.
- Make misleading clickbait the video cannot deliver on.
- Include real people's likeness or copyrighted characters unless the narrative is about them. If it is, describe them in general terms.
