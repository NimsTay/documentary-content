---
name: threejs-graphic-maker
description: Asks for a scene prompt, an orientation (horizontal 16:9 or vertical 9:16), a duration and a scene image to match, then writes one self-playing Three.js animated illustration as a single HTML file in a flat layered illustration style (flat color shapes, three step toon shading, thin dark outlines, halftone dots) and publishes it as a page artifact. No audio, no text, no user interaction. Use when the user wants a stylized poster-like illustrated animation, or a Three.js version of a scene image.
---

# Three.js Graphic Maker

Makes a flat, layered, printed-poster style illustration with cinematic camera movement. Every object must be recognisable at a glance.

`example.html` in this skill's folder is the reference for the default look and technique. Read it before writing. Reuse its helpers and approach, not its objects or its camera move, which is too small.

## Step 1: Ask for the inputs

If the user has not already given them, ask for all four in one message and wait:

1. **Scene prompt** - plain words: subject, setting, mood, what moves. Ask for more detail if it is vague.
2. **Orientation** - `horizontal` (16:9) or `vertical` (9:16).
3. **Duration** - total length of the video in seconds.
4. **Scene image** - path of the picture to match, or `none`.

Do not plan or code until all four are known.

## Step 2: Study the scene image

Open the scene image with the Read tool and list, in its original pixel size:

- Every object, back to front, with the pixel coordinates of its outline.
- The main colors of each object (as hex), and the light direction.
- The horizon height (the eye level of the picture).

The image wins over the scene prompt for layout, shapes, colors and style. The prompt only adds the motion and the camera move. Ignore words in the prompt that ask for a realistic or cinematic 3D render.

With `none`, design your own layout first and write it down the same way. Use a plum and purple base with cream, pink, peach, teal, gold and one glowing accent color.

## Step 3: The look (default for every scene)

- **Flat layered background**: walls, windows, shelves, furniture and light beams are flat shapes in plain colors (`MeshBasicMaterial`), stacked back to front.
- **3D only for the main objects**: build them from several clear parts (bands, plates, rims, openings, rivets), never one plain blob.
- **Shading**: `MeshToonMaterial` with a three step gradient map, one warm directional light and a purple ambient light.
- **Outlines**: thin dark `EdgesGeometry` lines on every 3D part, so shapes stay easy to tell apart.
- **Contrast**: neighboring objects must differ clearly in color or brightness. Paint simple flat shadows under objects.
- **Print texture**: a CSS halftone dot layer over the canvas at about 0.12 opacity.
- **Soft effects**: see-through light beams, a few dust specks, a small glow only around real light sources. Keep particles off the camera path, up close they read as big dark squares.
- **Never**: photorealism, bloom, blur, text, logos, visible faces.

## Step 4: Build it from image pixels (single HTML file)

- `importmap` to `three@0.160` on cdn.jsdelivr.net/npm, no other libraries.
- Level camera at the origin looking down -z, with a focal length of about 1.2 times the image height in pixels. Put the horizon at the right height with a shifted lens: `fullHeight = 2 * max(horizonY, imageHeight - horizonY)`, `fov = 2 * atan(fullHeight / 2 / focalLength)`, `aspect = imageWidth / fullHeight`, `camera.setViewOffset(imageWidth, fullHeight, 0, fullHeight / 2 - horizonY, imageWidth, imageHeight)`.
- Helpers like in `example.html`: image pixel to world point at a distance, image pixel on the table or ground, flat shapes from pixel points, outlined 3D parts, and shapes lying flat on a surface.
- **No flicker**: flat shapes that overlap at the same distance flash rapidly. Every flat shape helper (including shapes inside groups) must set `material.polygonOffset = true` and `material.polygonOffsetUnits = -4 * flatShapeCount`, with the count going up for each new shape, and shapes are created back to front. `example.html` does not do this yet, add it.
- Model each main object in a group whose units are image pixels (`scale = distance / focalLength`), with 0,0 at the middle of its base.
- The canvas keeps the orientation's ratio, as large as fits the window, centered on black.
- **One clock**: everything derives from the seconds since start, read from `performance.now()` inside a `requestAnimationFrame` loop, and holds on the last frame at the duration. No CSS animations or timers, because the video recorder replaces the page's clock.
- **Motion**: the prompt's small movements (glows pulse, lamps sway, dust drifts, light slides).

## Step 4b: Cinematic camera

The camera is the main source of movement. A small push in is not enough.

- Plan the move before coding: a start framing, at least one middle keyframe and an end framing, with times. Follow the prompt's camera move if it has one, made just as bold.
- Pick 2 or 3 moves that suit the scene and flow them into each other: crane down from high above, dolly in to a close up, orbit of 20 to 40 degrees around the hero object, low rise that reveals the background, lateral track past a foreground object, pull back to reveal.
- Travel far: the end framing shows the hero at least 1.6 times bigger or from a clearly different angle than the start.
- Camera position and look target each follow their own `CatmullRomCurve3`, with one eased progress over the whole duration. No cuts, no shake, no roll. With the shifted lens the look target lands at the horizon height, not the middle of the picture, so aim the look points with that in mind.
- One frame, at the start or the end, is framed like the scene image.
- **Parallax**: give layers real distance from each other, with a few foreground pieces close to the camera, so they slide past at different speeds.
- **Holds up from angles**: main objects and anything near the camera are 3D with finished sides and backs. Flat shapes are only for the far background, made much larger than the first frame needs, so no edge or empty space ever shows.
- A focus change is allowed only by fading or dimming layers, not by blur.

## Step 5: Write the file

Write code in the user's style: as basic as possible, explanatory variable and function names, comments on every section, no excess error handling, short calls on a single line.

## Step 6: Publish

- Save the HTML to `documentary-content/graphics/<filename>.html` (relative to the project root, folder created if missing), unless a path is given. Pick a short descriptive snake_case filename that includes the orientation, for example `desert_airport_horizontal.html`.
- Publish as a page artifact (a hand-built HTML page is the right type), unless told not to.
- In the reply: just give the file path and the artifact link. Do NOT open the HTML in a browser, and do not run it.
