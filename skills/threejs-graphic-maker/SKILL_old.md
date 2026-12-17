---
name: threejs-graphic-maker
description: Asks for a scene prompt, an orientation (horizontal 16:9 or vertical 9:16) and a duration, then writes one self-playing Three.js animated illustration as a single HTML file in a vintage mid-century modern airline-poster style (gouache, airbrushed gradients, halftone, cross hatching, ink blots) and publishes it as a page artifact. No audio, no text, no user interaction. Use when the user wants a stylized poster-like illustrated animation, graphic background or mid-century motion graphic in Three.js.
---

# Three.js Graphic Maker

Same engine and lessons as `threejs-animation-maker`, but the look is an illustrated 1950s travel poster, not a realistic render.

## Step 1: Ask for the inputs

If the user has not already given them, ask for all three in one message and wait:

1. **Scene prompt** - plain words: subject, setting, mood, what moves, the payoff moment. Ask for more detail if it is vague.
2. **Orientation** - `horizontal` (16:9) or `vertical` (9:16).
3. **Duration** - total length of the video in seconds.

Do not plan or code until all three are known.

## Step 2: The style bible (apply to every scene)

Original mid-century modern illustration with a subtle Bauhaus sense of balance. Smooth, elegant, flowing shapes, graceful curved silhouettes, soft airbrushed gradients, fine grain, matte gouache finish. Refined and airy, like a 1950s travel poster or a vintage airline ad background. Use vintage aircraft and airline posters as the reference.

- **Characters**: cohesive natural figures with fluid anatomy and simplified detail, drawn as soft plum silhouettes. Geometry belongs mainly to the sun, the architecture and the composition, not to the bodies. Build bodies from smooth lathe, tube and capsule shapes with blended joins. No stacked boxes.
- **Palette** (use all of them across the frame): dusty pink `#d9a0a8`, peach `#f4b894`, butter yellow `#f6df8a`, burnt orange `#c8561f`, fuchsia `#c2287a`, powder blue `#a9cbe0`, sage mint `#a8c9ae`, soft lavender `#bba8d8`, warm cream `#f6ecd6`, soft plum `#4a2c4f` for silhouettes.
- **Contrast colours to add** (pick 2 or 3 per scene): deep teal `#0f5a63`, ink indigo `#1e2a5a`, tomato red `#d8362b`, saturated marigold `#f0a81c`. Keep the overall picture rich and contrasty, with deep darks (plum, indigo) against cream and butter highlights.
- **Texture language**: halftone dot patterns in mid-tone shadows and sky gradients, a few soft ink blots, fine cross hatching in the darkest shadow areas, fine paper grain over everything. These are confined to the post pass and shader masks (see Step 4), not extra geometry.
- **Never**: stacked or blocky shapes, hard-edged cutouts, rough textures, heavy outlines, comic-book look, photorealism, hard early-2000s 3D look, visible faces, text, letters, logos, wires or ropes, crowds (a few figures at most).
- Make it visually appealing first: strong silhouette, one clear focal point, a big simple sun or circle shape for balance, generous airy negative space.

## Step 3: Plan before coding

Write a 5-line plan:

- Shots with start and end times (must add up to the duration). Prefer 1 to 3 long shots.
- Camera path per shot (3 to 6 points). Slow drifts, pans and gentle parallax only.
- Palette per shot: which 5 to 6 colours dominate, and the sun colour and position.
- The one hero motion per shot (aircraft gliding, sun rising, clouds drifting, a figure walking).
- The payoff moment (sun reaching its spot, plane crossing the sun, sky shifting to the warm colour).

## Step 4: Architecture (single HTML file)

**Engine** (carried over from threejs-animation-maker)
- `importmap` to `three@0.160` on cdn.jsdelivr.net/npm. Addons as needed: EffectComposer, RenderPass, ShaderPass.
- `THREE.ColorManagement.enabled = false` and raw custom shaders, so hex palette colours appear exactly as written. Skip OutputPass and tone mapping. Composer is a plain RenderPass first (always, or the screen stays black), then one custom grade ShaderPass. No Bloom.
- Pixel ratio capped at about 1.6. Use `samples: 4` on the render target.
- **Orientation**: horizontal is 16:9, vertical is 9:16. Size the canvas to the largest box of that ratio that fits the window, centered, with bars around it. In vertical use a wider vertical fov and compose the hero tall, with the sun and focal point on the vertical centre line.
- **One master clock `t`** in seconds from 0 to the chosen duration, then loops. EVERYTHING derives from `t` (camera, sun, clouds, motion), so scrubbing, pause and a seamless loop work. All periodic motion must complete whole cycles over the duration.
- Camera = position curve plus look curve (CatmullRomCurve3), eased parameter, no roll, almost no shake.
- No sound, no user interaction, no text.

**Look: how to get gouache instead of a 3D render**
1. **One shared GLSL chunk** with `paletteRamp(float x)` (maps a 0..1 value across 4 to 6 palette colours) and `skyColor(direction)`. Sky, ground, haze and objects all use it so the whole frame shares one palette.
2. **Poster material** for every object: toon-soft shading with a smooth wrapped-diffuse value fed through `paletteRamp` (no hard bands, soft airbrushed transitions), a gentle rim in butter yellow facing the sun, matte finish (no specular). Silhouette figures use soft plum with a faint lavender rim.
3. **Airbrushed gradients**: sky and big shapes get smooth vertical colour gradients (dusty pink to peach to butter yellow near the sun, powder blue and lavender away from it). Flat colour plains are not allowed.
4. **Shapes**: curved and flowing. Sun is a clean circle with 2 to 3 soft concentric rings. Architecture is simple curved geometry (arches, domes, long swooping canopies, slender towers) built with lathe, extrude-with-bevel or tube geometry. Clouds are long, flowing, layered horizontal ribbons built from smooth stretched spheres or shader-drawn shapes, never puffy blobs.
5. **Aircraft** (if any): sleek, curved vintage propeller or early jet silhouette built from lathe fuselage plus smooth tapered wing shapes, in cream, tomato red and teal. Keep it one hero, with a soft contrail ribbon that fades.
6. **Layered depth**: foreground silhouette shapes, midground hero, 2 to 4 distant layers fading toward the sky colour (atmospheric perspective by colour, like a poster, not by fog density). Overlap layers for depth.
7. **Post grade pass** (the main style carrier, one custom shader):
   - paper grain (fine, fixed-size noise, low amount, about 0.04)
   - **halftone**: rotated dot grid (about 45 degrees, cell size about 5 to 7 px of the shorter canvas side) drawn only where luminance is mid to low, dot radius scaling with darkness, blended softly at 0.25 to 0.4 strength so the dots read but never take over. Smooth edges with `smoothstep`, no hard cutouts.
   - **cross hatching**: two sets of fine diagonal lines (angles about 45 and 135 degrees), faded in only in the darkest 15 percent of luminance, low opacity, slightly wavering lines.
   - **ink blots**: a few soft-edged plum or indigo blobs in the corners and along shadows, from low-frequency noise thresholded with a wide smoothstep, very slow drift, opacity under 0.35.
   - split-tone (cool plum shadows, warm cream highlights), mild contrast curve, a light vignette, tiny UV wobble (under 0.0015) for a hand-made feel.
   - grade shader ends with `if (any(isnan(color)) || any(isinf(color))) color = vec3(0.96, 0.92, 0.84);`
   - a fade uniform for fading in at `t = 0` and out at the end.
8. **Life**: slow cloud ribbons sliding, a drifting sun glow, birds or a single aircraft gliding, light shimmer on water, tiny sparkles kept calm. All driven by `t`.
9. Particles and billboards: instanced quads with a radial alpha fade (never a visible square edge), kept out of the camera's path.

## Bugs that produced flashing black squares (avoid all of these)

- **Never write a reversed `smoothstep(high, low, x)`.** Undefined in GLSL, NaN on some GPUs. Write `1.0 - smoothstep(low, high, x)`.
- **Guard `normalize` of anything that can be zero** with `max(length, 0.000001)` or a tiny epsilon.
- Clamp every material output (`clamp(color, 0.0, 1.0)`) and end every custom shader with the NaN/inf fallback to a neutral cream.
- **A missing RenderPass first in the composer gives a black screen.**
- Tiny particles or billboards passing in front of the lens read as huge dark squares. Keep them off the camera path.

## Pitfalls (learned in threejs-animation-maker)

1. **No haze walls.** Keep mist and glow soft, low alpha and local. The hero must keep its silhouette.
2. **No blown-out whites.** Cream tops out at `#f6ecd6`. Never pure `#ffffff`.
3. **No blur**: no radial or motion blur, no chromatic aberration, no lens distortion.
4. **No bloom or glare.** The sun is a clean disc with soft rings, not a glowing flare. Glow sprites under 2 times the source width, opacity under 0.25, never stacked. Brighten the payoff by shifting palette and lighting more of the scene.
5. **Slow and smooth.** Fewer, longer shots, gentle camera speed, calm motion. Poster-like stillness with life in it.
6. **Frame the hero first.** The very first frame must already read as a finished poster, with the focal point clear and balanced. Never open on empty sky or ground.
7. **Not dark.** Even dusk and night scenes use lavender, indigo and plum midtones with butter-yellow lights. Sky and ground never drop below about 10 percent luminance. Check the middle frame of every shot: silhouette and key details must read.
8. **Keep geometry honest**: cameras stay out of objects, and figures and buildings sit on the ground you sampled.
9. **No text, no letters, no logos, no faces** (figures are seen from behind, far away or as silhouettes), **no wires or ropes** (use thick smooth ribbons if a line is needed), **no crowds**.

## Step 5: Write the file in stages

Order: renderer and grade pass, shared palette GLSL, sky and sun, ground and distant layers, hero object, secondary architecture and figures, life and particles, shots. Write code in the user's style: as basic as possible, explanatory variable and function names, comments on every section, no excess error handling, short calls on a single line.

## Step 6: Publish

- Save the HTML to `documentary-content/graphics/<filename>.html` (relative to the project root, folder created if missing). Pick a short descriptive snake_case filename that includes the orientation, for example `desert_airport_horizontal.html`.
- Publish as a page artifact (a hand-built HTML page is the right type).
- In the reply: just give the file path and the artifact link. Do NOT open the HTML in a browser, and do not run it.
