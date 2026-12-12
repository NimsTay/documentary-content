---
name: model_lookup_suggester
description: Asks for a doc name, reads the Render prompt of every scene in documentary-content/inputs/<docName>/horizontal/narrative.md and writes model_suggestions.md next to it with a bulleted list of 3D model search terms per scene. Use when the user asks for model search terms, model suggestions or what models to look up for the scenes of a documentary.
---

# Model Lookup Suggester

**Folders:** every `<docName>` folder has a `horizontal/` and a `vertical/` subfolder. Use `vertical/` for the vertical 9:16 mobile version (file names ending in `-mobile`), otherwise `horizontal/`.

## Steps

1. Ask the user for the doc name, unless they already gave it.
2. Read `documentary-content/inputs/<docName>/horizontal/narrative.md` (or `inputs/<docName>/horizontal/narrative.md` if already inside documentary-content). If it does not exist, tell the user and list the folders in `inputs/`. The narrative is made of scenes in this format:

```
## Scene #N
- Script: "<narration text>"
- Visual prompt: "<image prompt>"
- Direction: "<motion notes>"
- Render prompt: "<Blender render prompt>"
```

3. Read the `Render prompt` of every scene in the narrative. If a scene has no Render prompt, skip it and write a line about it at the end of model_suggestions.md.
4. For each scene, write search terms for finding 3D models online (Sketchfab, Poly Haven, CGTrader, Mixamo).
5. Write `model_suggestions.md` into the same folder as narrative.md. Do not print anything in chat. Only save the file.

## Output format

```markdown
# Model Suggestions

## Scene 1
- winter coat character
- big box store building
- parking lot lamp post
- steel bollard
- sedan car

## Scene 2
- 1960s sedan
- police officer character
- fire hydrant
```

The terms above are only an example. Write new ones from each scene's Render prompt.

## Rules

- One bulleted list per scene, headed `## Scene N`, in the order the scenes appear in the narrative. Do every scene.
- Only use things named in that scene's Render prompt. Do not invent objects.
- Each bullet is one search term of 1 to 4 words that works as a model search, like "1960s sedan" or "fire hydrant". No full sentences.
- Cover the people or characters (with clothing and era), vehicles, buildings, street furniture and props.
- Keep the era and style of the prompt in the term (for example "1960s" or "winter coat").
- Use about 5 to 10 terms per scene and no repeats inside a scene.
- Leave out lighting, camera, motion and material details, and anything about text, signs or logos.
