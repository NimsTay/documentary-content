---
name: threejs-animation-maker
description: Asks for a detailed animation prompt, a duration and a screen ratio (16:9 or 9:16), then writes one cinematic, self-playing Three.js animation as a single HTML file and publishes it as a page artifact. No audio, no text, no user interaction. Use when the user wants a 3D animation, cinematic Three.js scene, or animated HTML shot sequence.
---

# Three.js Animation Maker

## Step 1: Ask for the inputs

If the user has not already given them, ask for all four in one message:

0. **docName** - the documentary's folder name. The HTML file is saved in `documentary-content/<docName>/` (create the folder if missing).
1. **Animation prompt** - a detailed description in plain words (subject, setting, mood, key moments, the payoff moment). Ask for more detail if it is vague.
2. **Duration** - total length in seconds.
3. **Screen ratio** - 16:9 (landscape) or 9:16 (portrait).

Do not start planning or coding until all four are known.

## Step 2: Plan before coding

Write a 5-line plan:

- Shots with start and end times (they must add up to the duration)
- Camera path (3 to 8 points per shot)
- Time-of-day keys
- The one "hero effect" per shot
- The payoff moment (a light-up, an impact, a reveal)

Everything on screen must serve the subject; drop anything that does not.

## Step 3: Architecture (single HTML file)

- `importmap` to `three@0.160` on cdn.jsdelivr.net/npm; addons: EffectComposer, RenderPass, UnrealBloomPass, OutputPass, ShaderPass, BufferGeometryUtils, RoomEnvironment (for metal reflections).
- Renderer: ACES filmic tone mapping, HalfFloat render target with `samples:4`, pixel ratio capped at about 1.6.
- Composer order: RenderPass first (always), then Bloom, Output (tone map), then a custom grade pass. Every pass after the first reads the previous pass's picture, so a missing RenderPass leaves the screen black.
- Grade pass: gentle vignette, fine film grain, a fade uniform. Nothing else (see Pitfalls). Exception: for a painted or illustrated look, the grade pass may also do the wobble, smear and split-tone described in "Realism and scene complexity". For fully custom-shader scenes, a plain Render then grade composer (no Bloom, no OutputPass) is safest.
- Frame to the chosen ratio (16:9 or 9:16): size the canvas to the largest box of that ratio that fits the window, centered, black bars around it. For 16:9 an optional 2.39:1 letterbox toggle is allowed; skip it for 9:16.
- One master clock `t` in seconds that runs from 0 to the chosen duration, then loops. EVERYTHING derives from `t`: camera, time of day, lights turning on, effects. That makes scrubbing, pause and loop work.
- Shots: array of `{t0,t1,mode,pos:CatmullRomCurve3,look:CatmullRomCurve3,fov:[a,b],bloom,shake,ease}`. Camera = pos curve + look curve, eased param, tiny noise handheld sway, no roll. In 9:16 use a wider vertical fov and compose the hero tall.
- Time-of-day keyframes (sky top, horizon, sun colour/intensity/elevation/azimuth, ambient, fog colour/density, stars, moon, exposure) interpolated by `t`. Share one uniforms object across all custom shaders.
- Sky: custom dome shader (gradient, faint sun halo, fbm clouds, stars, moon). Use exponential fog everywhere, including custom shaders.
- Cuts between very different spaces (outdoors to indoors): build the interior far away in the same scene, toggle group visibility, and hide the sky. Hide a cut with a 0.3 s fade to black, never a white flash.
- Particles (mist, dust, sparks, lamp glow): instanced billboard quads with a custom shader, not `Points`, because point size is capped on some GPUs. Soft procedural alpha; fade near the camera.
- Terrain: heightfield function sampled for both mesh and object placement; vertex colours from slope and noise; fragment noise for grain. Use two LODs if the world is big.
- Large instance counts (trees, windows, poles): InstancedMesh or merged geometry. City windows: one canvas albedo and one emissive texture; per-building light-up threshold attribute so lights ignite as a wave.
- Materials: procedural canvas textures (stone, brick, tile, dials, plaques); MeshStandardMaterial with `envMap` for brass and iron.
- NO sound or audio, NO user interaction, NO text.

## Realism and scene complexity (learned from the ruined-battlefield orbit)

A scene that looks like a flat prerendered cel is under-built. Aim for these layers, in this order of importance:

1. **One shared sky function in GLSL** (`skyColor(direction)`), used by the sky dome, by reflections on metal and water, and by `hazeColor(direction)` for distance fog. Everything then shares one light and one palette. Build the sky with: gradient that changes by azimuth (warm toward the sun, cool away), sun disc plus soft halo, a big warped fbm cloud wall with lit edges (shade by sampling the noise again offset toward the sun), thin cirrus streaks, low coloured clouds near the horizon.
2. **Custom paint/PBR-lite material** instead of flat colours: half-Lambert sun plus hemisphere sky light, golden rim facing the sun, specular glint, fresnel sky reflection (`reflect()` into `skyColor`), noise bump through `dFdx/dFdy` (dents, scratches), patch colours (rust, bronze wear, dark ash), contact darkening near the ground, local point-light from glowing props, exponential haze toward `hazeColor`. Use world-position noise so objects keep their texture while the camera moves.
3. **Ground with character**: vast low-frequency heightfield, mottled colour, mirror puddles that reflect the sky, ash or frost specks fading with distance. Never a flat plain colour.
4. **Hero object with real detail**: smooth lathe shells, rim tori, rivets, plates, cracks (thin tubes), ink outline made from an inflated back-face copy (smooth-normal meshes only). Fake contact shadows with soft dark decal planes pushed away from the sun.
5. **Layered world**: hero, then midground with 3 to 6 varied structures (different heights, leaning, details such as platforms, struts, chimneys), then rubble scatter, then distant silhouettes fading into haze, then sky. Place some structures all around, not only in front, when the camera orbits.
6. **Life**: smoke trails that rise, drift and fade (billboards facing the camera with radial fade), falling ash or dust, a flickering light, all driven by the master clock so the loop is seamless.
7. **Painted or photographic finish in one post pass**: tiny UV wobble, small brush smear, split-tone grade (cool shadows, warm highlights), mild contrast curve, paper or film grain, light vignette. Match the requested art style here, not with extra geometry. When a reference image is given, copy its palette, sun position, cloud shapes and composition first.
8. **Camera**: when asked to orbit, do one smooth circle with an ease that is slowest on the hero view and seamless at the loop point; vary height and radius slightly; keep the camera path clear of every object.

## Bugs that produced flashing black squares (avoid all of these)

- **Never write a reversed `smoothstep(high, low, x)`.** It is undefined in GLSL and gives NaN on some GPUs. Write `1.0 - smoothstep(low, high, x)`.
- **Guard `normalize` of anything that can be zero** (bump-mapped normals, cross products): use `max(length, 0.000001)` or add a tiny epsilon.
- **Bloom spreads one bad pixel into a screen-sized black square.** Keep bloom off unless it is clearly needed; if used, clamp every material output (`clamp(color, 0.0, 2.0)`) and add `if (any(isnan(color)) || any(isinf(color))) color = neutral;` at the end of the sky, material and final grade shaders.
- **Camera-path objects:** tiny particles (ash, dust, sparks) and billboards can pass right in front of the lens and look like huge dark squares. Keep particles out of the ring or path the camera travels on.
- **Billboard quads need a radial alpha fade** so their square edge never shows.
- **Black screen from a missing RenderPass.** Any chain that starts with BokehPass, ShaderPass or OutputPass reads an empty picture unless a `RenderPass` comes first. Always add `new RenderPass(scene, camera)` as the first pass.
- Use `THREE.ColorManagement.enabled = false` with raw custom shaders so hex colours appear as written; skip OutputPass and tone mapping in that case.

## Pitfalls learned the hard way

1. **No haze.** Mist and fog billboards must be low in alpha, low in height and kept near their source. Heavy mist plus bright light turns the subject into a white wall.
2. **No blown-out whites.** Light water, snow and fog surfaces at roughly 0.6 to 1.0 before tone mapping. Add streaks and shadow contrast so the hero object keeps its shape.
3. **No blur.** Do not add radial or motion blur, strong chromatic aberration or big lens distortion. Keep CA under 0.001 and distortion under 0.02. Sharpness reads as realism.
4. **Very little glow. This has gone wrong before: glows, shines and glares came out far too bright.**
   - Bloom threshold at or above 1.5 by day and 1.2 at night, strength 0.1 to 0.25, radius about 0.3. A shot's `bloom` value never goes above 0.3, the payoff beat included.
   - Emissive values 0.6 to 1.2. `toneMappingExposure` 1.0 to 1.2. Never below 1.0, even at night.
   - Glow sprites and light halos: small (no wider than 2 times the lamp), opacity under 0.25, and never several additive layers stacked.
   - Sun and moon: a small soft disc with a faint halo. No lens flares, god-ray sheets or glare streaks.
   - Metal, glass and water: roughness at or above 0.25 and `envMapIntensity` at or below 0.6, so highlights do not sparkle white.
   - Brighten the payoff beat by lighting more of the scene, not by adding glow.
5. **Slow and smooth.** Camera speed under about 100 m/s at the scene's scale; fewer, longer shots; low shake. For long distances, cut between two slow shots instead of sprinting along the whole path.
6. **Frame the hero first.** Open on a view where the main subject fills the frame and reads instantly (full silhouette, correct distance). Never open on empty water, sky or ground.
7. **Calm detail motion.** Rotating machinery about 0.4 rad/s. Electric arcs and flickers need a hold time of 0.15 to 0.4 s and a re-jitter rate of about 15 Hz, not a new random pose every frame.
8. **Light direction matters.** Put the sun behind the camera when the hero must be front-lit or a rainbow is wanted.
9. **Keep geometry honest.** Sample the terrain function for placement; keep cameras out of rock and buildings; check camera paths against building heights.
10. **No text** unless asked. No titles, subtitles or labels.
11. **No dark scenes.** Night is a blue-grey mood, not black. Keep these floors so the viewer can always read the subject:
    - Ambient or hemisphere light at intensity 0.5 or more, with a visible blue-grey colour (never near-black like `0x0a0c14`).
    - At least one fill light on the hero, and at least one key light, at night too.
    - Night sky and fog colours at a visible luminance (for example `#1a2338` or lighter), not `#000` or deep navy.
    - Sky and ground never drop below about 10 percent luminance in any shot.
    - Grade pass may lift shadows: `color = pow(color, vec3(0.9))` before the vignette.
    - Check the middle frame of every shot: the hero's silhouette and key details must be readable without brightening the screen.

## Step 4: Write the file in stages

Build in this order: renderer and post-FX, environment, terrain and water, hero object, secondary objects, interior or detail set, shots.

## Step 5: Publish

- Save the HTML file to `documentary-content/<docName>/<filename>.html` (relative to the project root, folder created if needed). Pick a short descriptive snake_case filename.
- Publish as a page artifact (a hand-built HTML page is the right type for an interactive 3D scene).
- In the reply: just give the file and the artifact link. Do NOT open the HTML in Claude or a browser, and do not run it.
