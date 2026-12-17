// Bridge server between the video-studio React app and the documentary pipeline
// It runs the exact same claude skill commands and python scripts (with the same arguments) as src/orchestrator.py,
// serves the generated files (images, audio, videos, md) to the browser, and saves the few json files the user fills in
// (animation_scenes_type.json, focal_coords.json) plus the chosen real photos.
// Every address starts with the orientation: /api/horizontal/docs/elec/... or /api/vertical/docs/elec/...
// Every docName folder has a horizontal/ and a vertical/ subfolder, and vertical (9:16 mobile) file names end with "-mobile"
// TO RUN (from the video-studio folder): node server.js
import express from "express";
import { spawn } from "child_process";
import fs from "fs";
import os from "os";
import path from "path";
import dotenv from "dotenv";
import { fileURLToPath } from "url";

// video-studio (the STUDIO folder) sits inside documentary-content, which is inside documentary_app
const videoStudioFolder = path.dirname(fileURLToPath(import.meta.url));
const documentaryAppFolder = path.resolve(videoStudioFolder, "..", "..");
const contentFolder = path.join(documentaryAppFolder, "documentary-content");

// The .env with the API keys and the claude token is in documentary_app (same file the python scripts load)
dotenv.config({ path: path.join(documentaryAppFolder, ".env") });

// The python from the project venv (the orchestrator runs scripts with the python that runs it), can be changed with PYTHON_PATH
const pythonPath = process.env.PYTHON_PATH || path.join(documentaryAppFolder, "venv", "bin", "python");

// Full path to the Claude Code CLI, since ~/.local/bin is not always on PATH (same as the orchestrator)
const claudeCliPath = path.join(os.homedir(), ".local", "bin", "claude");

// Tools Claude Code is allowed to use without asking, since it runs headless (same as the orchestrator)
const claudeAllowedTools = "Read Write Edit Bash WebSearch WebFetch";

// Every child process gets the same environment as the orchestrator gives it:
// the claude CLI only reads its token from CLAUDE_CODE_OAUTH_TOKEN, and PYTHONUNBUFFERED makes python print logs right away
const childEnvironment = { ...process.env, CLAUDE_CODE_OAUTH_TOKEN: process.env.CLAUDE_SHORT_LIVED_TOKEN, PYTHONUNBUFFERED: "1" };

// The 4 skills the orchestrator runs in parallel after the storyboard, with the output file each one makes
// verticalNote is added to the prompt for a vertical video (same text as in the orchestrator)
const parallelSkills = [
  { skillName: "/real-image-suggester", outputFileName: "real_images_suggestions.md", verticalNote: "" },
  { skillName: "/youtube-thumbnail-prompt", outputFileName: "thumbnail-prompt.md", verticalNote: " Make the thumbnail vertical 9:16, 1080x1920, instead of 16:9." },
  { skillName: "/titles-json-maker", outputFileName: "titles.json", verticalNote: " Make only 3 or 4 sections, because this video is about 3 minutes long." },
  { skillName: "/model_lookup_suggester", outputFileName: "model_suggestions.md", verticalNote: "" },
];

// Every running or finished step, keyed by "orientation/docName/stepName", holds { status: "running" | "done" | "failed", logLines: [] }
const jobsByName = {};

const app = express();
app.use(express.json());

// Serve every file in documentary-content (images, audio, videos, inputs) so the browser can show them, e.g. /files/images/elec/scene_1.png
app.use("/files", express.static(contentFolder));


// ---------- helpers that build the same paths and commands as the orchestrator ----------

// inputs/<docName>/<orientation>, relative to documentary-content like in the orchestrator
function getDocFolder(docName, orientation) {
  return "inputs/" + docName + "/" + orientation;
}

// Vertical files end with "-mobile", e.g. "titles.json" -> "titles-mobile.json". Horizontal names stay the same
function addFileSuffix(fileName, orientation) {
  if (orientation === "vertical") {
    return fileName.replace(/(\.[^.]+)$/, "-mobile$1");
  }
  return fileName;
}

// A file in the doc folder, e.g. inputs/elec/horizontal/titles.json or inputs/elec/vertical/titles-mobile.json
function getDocFilePath(docName, orientation, fileName) {
  return getDocFolder(docName, orientation) + "/" + addFileSuffix(fileName, orientation);
}

// inputs/<docName>/narrative.md
function getNarrativePath(docName, orientation) {
  return getDocFilePath(docName, orientation, "narrative.md");
}

// The name a step is saved under in jobsByName, e.g. "vertical/elec/images"
function getJobName(docName, orientation, stepName) {
  return orientation + "/" + docName + "/" + stepName;
}

// Same note the orchestrator adds to every skill prompt so the skill doesn't stop to ask questions
function getNoQuestionsNote(docName, orientation) {
  const noQuestionsNote = " You are running non-interactively with no user to answer questions. Do not ask anything. The doc name is " + docName + ". Overwrite any existing output files without asking. We are inside the documentary-content folder, so the doc folder is " + getDocFolder(docName, orientation) + "/. Every docName folder (inputs, images, audio, videos, renders, assets) has a horizontal and a vertical subfolder, always use the " + orientation + " one.";
  // The skills always use the normal file names, so for a vertical video tell them to use the -mobile ones
  if (orientation === "vertical") {
    return noQuestionsNote + " This is the vertical 9:16 mobile version of the video. Every file you read or write in the doc folder has -mobile at the end of its name, for example titles-mobile.json instead of titles.json. Never create or change a file without -mobile, those belong to the horizontal version.";
  }
  return noQuestionsNote;
}

// Same claude command as build_claude_command in the orchestrator
function buildClaudeArguments(docName, orientation, skillPrompt) {
  // stream-json (with --verbose) prints every message and tool call as it happens, instead of only the final answer
  return ["-p", skillPrompt + getNoQuestionsNote(docName, orientation), "--allowedTools", claudeAllowedTools, "--output-format", "stream-json", "--verbose"];
}

// Turns one line of claude's stream-json output into readable log text, or "" for events not worth showing
function makeClaudeLineReadable(outputLine) {
  let claudeEvent;
  try {
    claudeEvent = JSON.parse(outputLine);
  } catch {
    // Not json (for example a plain error message), show it as it is
    return outputLine;
  }
  if (claudeEvent.type === "result") {
    return "[result] " + claudeEvent.result;
  }
  if (claudeEvent.type !== "assistant") {
    return "";
  }
  // An assistant message holds text and tool calls, e.g. "[tool] Write {...}"
  // Other block types (like "thinking") have no text or tool call to show
  return claudeEvent.message.content
    .map((block) => {
      if (block.type === "text") {
        return block.text;
      }
      if (block.type === "tool_use") {
        return "[tool] " + block.name + " " + JSON.stringify(block.input).slice(0, 200);
      }
      return "";
    })
    .join("\n");
}

// Turns a path relative to documentary-content into a full path
function getFullPath(relativePath) {
  return path.join(contentFolder, relativePath);
}

// Lists the files in a folder (relative to documentary-content), or an empty list if the folder doesn't exist yet
function listFolder(relativeFolderPath) {
  const fullFolderPath = getFullPath(relativeFolderPath);
  if (!fs.existsSync(fullFolderPath)) {
    return [];
  }
  return fs.readdirSync(fullFolderPath);
}

// Reads a json file in documentary-content, or returns null if it is missing or empty
function readJsonFile(relativeFilePath) {
  const fullFilePath = getFullPath(relativeFilePath);
  if (!fs.existsSync(fullFilePath) || fs.readFileSync(fullFilePath, "utf8").trim() === "") {
    return null;
  }
  return JSON.parse(fs.readFileSync(fullFilePath, "utf8"));
}

// Finds the file for a scene in a folder no matter its extension, e.g. audio/elec/scene_3.mp3 -> "scene_3.mp3" (or "scene_3-mobile.mp3" for vertical)
function findSceneFile(fileNames, sceneNumber, orientation) {
  const fileNameStart = "scene_" + sceneNumber + (orientation === "vertical" ? "-mobile." : ".");
  return fileNames.find((fileName) => fileName.startsWith(fileNameStart)) || null;
}

// Splits narrative.md into scenes the same way image_generator.py does, returns [{ sceneNumber, scriptText, threejsPrompt, hasThreejsPrompt }]
function readScenes(docName, orientation) {
  const fullNarrativePath = getFullPath(getNarrativePath(docName, orientation));
  if (!fs.existsSync(fullNarrativePath)) {
    return [];
  }
  const narrativeText = fs.readFileSync(fullNarrativePath, "utf8");
  const sceneBlocks = narrativeText.split(/^(?:#+ )?scene #/im).slice(1);
  return sceneBlocks.map((sceneBlock) => {
    const sceneNumber = parseInt(sceneBlock.match(/\d+/)[0]);
    const scriptMatch = sceneBlock.match(/^(?:[*-] )?script: (.+)/im);
    // Same check as threejs_scene_info.py: a prompt that is empty, null or none doesn't count
    const threejsPromptMatch = sceneBlock.match(/^[#*\- ]*threejs-prompt:[ \t]*(.*)/im);
    const hasThreejsPrompt = threejsPromptMatch !== null && !["", "null", "none"].includes(threejsPromptMatch[1].trim().toLowerCase());
    const threejsPrompt = hasThreejsPrompt ? threejsPromptMatch[1].trim() : "";
    return { sceneNumber: sceneNumber, scriptText: scriptMatch ? scriptMatch[1] : "", threejsPrompt: threejsPrompt, hasThreejsPrompt: hasThreejsPrompt };
  });
}

// Starts one step as a child process and keeps its printed output so the web app can show it
// whenFinished runs after the process ends (used to clean up ffmpeg like the orchestrator does)
function startJob(jobName, command, commandArguments, whenFinished) {
  // Don't start the same step twice while it is still running
  if (jobsByName[jobName] && jobsByName[jobName].status === "running") {
    return;
  }

  const job = { status: "running", logLines: [] };
  jobsByName[jobName] = job;

  // stdin is ignored (no keyboard input), same as stdin=subprocess.DEVNULL in the orchestrator
  const childProcess = spawn(command, commandArguments, { cwd: contentFolder, env: childEnvironment, stdio: ["ignore", "pipe", "pipe"] });

  // Keep the last 500 printed lines from stdout and stderr
  function saveOutput(outputChunk) {
    job.logLines.push(...outputChunk.toString().split("\n").filter((line) => line.trim() !== ""));
    job.logLines = job.logLines.slice(-500);
  }

  // Claude prints one json event per line, and a chunk can end in the middle of a line, so keep the unfinished part for the next chunk
  let unfinishedClaudeLine = "";
  function saveClaudeOutput(outputChunk) {
    const claudeLines = (unfinishedClaudeLine + outputChunk.toString()).split("\n");
    unfinishedClaudeLine = claudeLines.pop();
    saveOutput(claudeLines.map(makeClaudeLineReadable).join("\n"));
  }

  const isClaudeJob = command === claudeCliPath;
  childProcess.stdout.on("data", isClaudeJob ? saveClaudeOutput : saveOutput);
  childProcess.stderr.on("data", saveOutput);

  childProcess.on("close", (exitCode) => {
    job.status = exitCode === 0 ? "done" : "failed";
    job.logLines.push("---- finished with exit code " + exitCode + " ----");
    if (whenFinished) {
      whenFinished();
    }
  });
}

// Same clean up as the orchestrator's finally block: kill every ffmpeg process so they don't pile up in memory
function killLeftoverFfmpeg() {
  spawn("pkill", ["-9", "-i", "ffmpeg"]);
}

// Turns the scene numbers of one animator in animation_scenes_type.json into names like "scene_7" (same as the orchestrator)
function getSceneNamesForAnimator(docName, orientation, animatorKey) {
  const animationScenes = readJsonFile(getDocFilePath(docName, orientation, "animation_scenes_type.json"));
  return animationScenes[animatorKey].map((sceneEntry) => "scene_" + String(sceneEntry).replace("scene_", ""));
}


// ---------- real_images_suggestions.md reading and writing ----------

// Splits real_images_suggestions.md into its header and one section per "## Scene N"
// Returns { headerText, sceneSections: [{ sceneNumber, options: [ ...json entries ] }] }
function readRealImageSuggestions(docName, orientation) {
  const suggestionsPath = getFullPath(getDocFilePath(docName, orientation, "real_images_suggestions.md"));
  if (!fs.existsSync(suggestionsPath)) {
    return null;
  }
  const suggestionsText = fs.readFileSync(suggestionsPath, "utf8");
  const textParts = suggestionsText.split(/^## Scene /m);
  const sceneSections = textParts.slice(1).map((sectionText) => {
    const sceneNumber = parseInt(sectionText.match(/^\d+/)[0]);
    const jsonMatch = sectionText.match(/```json([\s\S]*?)```/);
    let options = [];
    if (jsonMatch) {
      // The skill leaves trailing commas like "},\n ]" which JSON.parse refuses, so drop them first
      const cleanedJsonText = jsonMatch[1].replace(/,(\s*[\]}])/g, "$1");
      // The skill sometimes leaves out the outer braces around "scene N": [...], so add them
      const bracedJsonText = cleanedJsonText.trim().startsWith("{") ? cleanedJsonText : "{" + cleanedJsonText + "}";
      const parsedJson = JSON.parse(bracedJsonText);
      options = Object.values(parsedJson)[0];
    }
    return { sceneNumber: sceneNumber, options: options };
  });
  return { headerText: textParts[0], sceneSections: sceneSections };
}

// Writes real_images_suggestions.md back in the skill's format (header, then "## Scene N" + json block + "---" for each scene)
// "caption" stays the last key, because the animators find it with a regex that expects nothing after it on the line
function writeRealImageSuggestions(docName, orientation, suggestions) {
  let suggestionsText = suggestions.headerText;
  for (const sceneSection of suggestions.sceneSections) {
    const orderedOptions = sceneSection.options.map((option) => ({
      script: option.script || "",
      filename: option.filename || "",
      "search terms": option["search terms"] || "",
      license: option.license || "",
      attribution: option.attribution || "",
      caption: option.caption || "",
    }));
    const sceneJson = { ["scene " + sceneSection.sceneNumber]: orderedOptions };
    suggestionsText += "## Scene " + sceneSection.sceneNumber + "\n\n```json\n" + JSON.stringify(sceneJson, null, 2) + "\n```\n\n---\n\n";
  }
  fs.writeFileSync(getFullPath(getDocFilePath(docName, orientation, "real_images_suggestions.md")), suggestionsText);
}

// Builds a download link for a Commons file name or a pasted link
// "File:Edison.jpg" or a commons.wikimedia.org/wiki/File:... page link become a Special:FilePath link (redirects to the image, 1920px wide)
function getImageDownloadUrl(filenameOrLink) {
  const commonsPageMatch = filenameOrLink.match(/commons\.wikimedia\.org\/wiki\/(File:.+)$/);
  if (commonsPageMatch) {
    return "https://commons.wikimedia.org/wiki/Special:FilePath/" + commonsPageMatch[1].replace("File:", "") + "?width=1920";
  }
  if (filenameOrLink.startsWith("File:")) {
    return "https://commons.wikimedia.org/wiki/Special:FilePath/" + encodeURIComponent(filenameOrLink.replace("File:", "")) + "?width=1920";
  }
  return filenameOrLink;
}

// Removes any real photo already saved for a scene, e.g. images/<doc>/real_photos/scene_3.jpg
function removeRealPhoto(docName, orientation, sceneNumber) {
  const realPhotosFolder = "images/" + docName + "/" + orientation + "/real_photos";
  const existingPhoto = findSceneFile(listFolder(realPhotosFolder), sceneNumber, orientation);
  if (existingPhoto) {
    fs.unlinkSync(getFullPath(realPhotosFolder + "/" + existingPhoto));
  }
}

// Downloads the chosen photo into images/<doc>/real_photos/scene_N.<ext>, where the animators look for it
async function downloadRealPhoto(docName, orientation, sceneNumber, filenameOrLink) {
  const downloadUrl = getImageDownloadUrl(filenameOrLink);
  // Same generic User-Agent image_generator.py uses for Commons
  const imageResponse = await fetch(downloadUrl, { headers: { "User-Agent": "documentary-image-script" } });
  const imageBytes = Buffer.from(await imageResponse.arrayBuffer());

  // Pick the extension from the content type the server sent back
  const contentType = imageResponse.headers.get("content-type") || "";
  let fileExtension = ".jpg";
  if (contentType.includes("png")) {
    fileExtension = ".png";
  }

  const realPhotosFolder = "images/" + docName + "/" + orientation + "/real_photos";
  fs.mkdirSync(getFullPath(realPhotosFolder), { recursive: true });
  removeRealPhoto(docName, orientation, sceneNumber);
  const photoFileName = addFileSuffix("scene_" + sceneNumber + fileExtension, orientation);
  fs.writeFileSync(getFullPath(realPhotosFolder + "/" + photoFileName), imageBytes);
}


// ---------- status ----------

// Everything the web app needs to draw every module for one doc
app.get("/api/:orientation/docs/:docName/status", (request, response) => {
  const { docName, orientation } = request.params;
  const docFolder = getDocFolder(docName, orientation);
  const docFolderFiles = listFolder(docFolder);

  // Jobs for this doc, keyed by step name
  const docJobs = {};
  for (const jobName of Object.keys(jobsByName)) {
    const jobNameStart = getJobName(docName, orientation, "");
    if (jobName.startsWith(jobNameStart)) {
      docJobs[jobName.replace(jobNameStart, "")] = jobsByName[jobName];
    }
  }

  // Which of the 4 parallel skill outputs exist
  const skillOutputs = parallelSkills.map((skill) => ({
    skillName: skill.skillName,
    outputFileName: addFileSuffix(skill.outputFileName, orientation),
    outputExists: docFolderFiles.includes(addFileSuffix(skill.outputFileName, orientation)),
  }));

  // Every scene with the files that exist for it
  const imageFiles = listFolder("images/" + docName + "/" + orientation);
  const audioFiles = listFolder("audio/" + docName + "/" + orientation);
  const clipFiles = listFolder("videos/" + docName + "/" + orientation + "/animated_narrated_clips");
  const realPhotoFiles = listFolder("images/" + docName + "/" + orientation + "/real_photos");
  // The Three.js animations, step 8 links to them
  const htmlFiles = listFolder("threejs_animations/" + docName + "/" + orientation);
  const scenes = readScenes(docName, orientation).map((scene) => ({
    sceneNumber: scene.sceneNumber,
    scriptText: scene.scriptText,
    threejsPrompt: scene.threejsPrompt,
    imageFile: findSceneFile(imageFiles, scene.sceneNumber, orientation),
    hasThreejsPrompt: scene.hasThreejsPrompt,
    audioFile: findSceneFile(audioFiles, scene.sceneNumber, orientation),
    clipFile: findSceneFile(clipFiles, scene.sceneNumber, orientation),
    realPhotoFile: findSceneFile(realPhotoFiles, scene.sceneNumber, orientation),
    htmlFile: findSceneFile(htmlFiles, scene.sceneNumber, orientation),
  }));

  response.json({
    docFolderExists: fs.existsSync(getFullPath(docFolder)),
    narrativeExists: docFolderFiles.includes(addFileSuffix("narrative.md", orientation)),
    skillOutputs: skillOutputs,
    scenes: scenes,
    animationScenes: readJsonFile(getDocFilePath(docName, orientation, "animation_scenes_type.json")),
    focalCoords: readJsonFile(getDocFilePath(docName, orientation, "focal_coords.json")),
    finalVideoExists: fs.existsSync(getFullPath("videos/" + docName + "/" + orientation + "/" + addFileSuffix("final_video.mp4", orientation))),
    descriptionExists: docFolderFiles.includes(addFileSuffix("description.md", orientation)),
    jobs: docJobs,
  });
});

// Reads one text file from the doc folder (the skill outputs), e.g. /api/horizontal/docs/elec/text/titles.json
app.get("/api/:orientation/docs/:docName/text/:fileName", (request, response) => {
  const textFilePath = getFullPath(getDocFolder(request.params.docName, request.params.orientation) + "/" + request.params.fileName);
  response.json({ text: fs.existsSync(textFilePath) ? fs.readFileSync(textFilePath, "utf8") : "" });
});


// ---------- pipeline steps (same commands and arguments as the orchestrator) ----------

// Step 1: write the storyboard narrative and save it to narrative.md
app.post("/api/:orientation/docs/:docName/storyboard", (request, response) => {
  const { docName, orientation } = request.params;
  const videoTopic = request.body.videoTopic || "";
  // The vertical storyboard has its own skill
  const storyboardSkillName = orientation === "vertical" ? "/documentary-storyboard-vertical" : "/documentary-storyboard";
  fs.mkdirSync(getFullPath(getDocFolder(docName, orientation)), { recursive: true });

  // Skip the storyboard if narrative.md already exists
  if (fs.existsSync(getFullPath(getNarrativePath(docName, orientation)))) {
    return response.json({ message: "Skipping " + storyboardSkillName + ", " + getNarrativePath(docName, orientation) + " already exists" });
  }

  let storyboardPrompt = storyboardSkillName + " Topic: " + videoTopic + ". Save the numbered scenes (only the scenes, in the skill's scene format) to " + getNarrativePath(docName, orientation) + ".";
  // The title cards add about 25 seconds, so the narration is a bit under 3 minutes
  if (orientation === "vertical") {
    storyboardPrompt += " Write about 380 words of script in total, because title cards are added later and the finished video should be about 3 minutes.";
  }
  startJob(getJobName(docName, orientation, "storyboard"), claudeCliPath, buildClaudeArguments(docName, orientation, storyboardPrompt));
  response.json({ message: "started" });
});

// Step 2: run the 4 skills at the same time, each only if its output doesn't exist yet
app.post("/api/:orientation/docs/:docName/skills", (request, response) => {
  const { docName, orientation } = request.params;
  for (const skill of parallelSkills) {
    if (fs.existsSync(getFullPath(getDocFilePath(docName, orientation, skill.outputFileName)))) {
      continue;
    }
    let skillPrompt = skill.skillName + " Read the narrative from " + getNarrativePath(docName, orientation) + ".";
    if (orientation === "vertical") {
      skillPrompt += skill.verticalNote;
    }
    startJob(getJobName(docName, orientation, skill.skillName), claudeCliPath, buildClaudeArguments(docName, orientation, skillPrompt));
  }
  response.json({ message: "started" });
});

// Step 3: make the scene images
app.post("/api/:orientation/docs/:docName/images", (request, response) => {
  const { docName, orientation } = request.params;
  startJob(getJobName(docName, orientation, "images"), pythonPath, ["src/image_generator.py", docName, getNarrativePath(docName, orientation), "--orientation", orientation]);
  response.json({ message: "started" });
});

// Step 6: save which animator makes each scene, in the format the orchestrator and animators read
// Body: { parallax: [2, 5], video: [1], threejs: [3] } ("render" is kept as an empty list since the Blender steps are off)
app.post("/api/:orientation/docs/:docName/animation-scenes", (request, response) => {
  const { docName, orientation } = request.params;
  const animationScenes = {
    parallax: request.body.parallax,
    video: request.body.video,
    render: [],
    threejs: request.body.threejs,
  };
  fs.writeFileSync(getFullPath(getDocFilePath(docName, orientation, "animation_scenes_type.json")), JSON.stringify(animationScenes, null, 4));
  response.json({ message: "saved" });
});

// Step 7: save the focal points clicked in the web app, same format image_coords_extractor.py writes: { "scene_1": { "x": 1121, "y": 1109 } }
app.post("/api/:orientation/docs/:docName/focal-coords", (request, response) => {
  const { docName, orientation } = request.params;
  fs.writeFileSync(getFullPath(getDocFilePath(docName, orientation, "focal_coords.json")), JSON.stringify(request.body, null, 4));
  response.json({ message: "saved" });
});

// Step 5: make the narration audio for every scene
app.post("/api/:orientation/docs/:docName/narration", (request, response) => {
  const { docName, orientation } = request.params;
  startJob(getJobName(docName, orientation, "narration"), pythonPath, ["src/narration_voice_generator.py", docName, getNarrativePath(docName, orientation), "--orientation", orientation]);
  response.json({ message: "started" });
});

// Step 8: make the Three.js animations and narrated clips of the scenes picked as threejs (the renderer runs threejs_html_maker.py first)
app.post("/api/:orientation/docs/:docName/threejs", (request, response) => {
  const { docName, orientation } = request.params;
  startJob(getJobName(docName, orientation, "threejs"), pythonPath, ["src/threejs_scene_renderer.py", docName, "--orientation", orientation], killLeftoverFfmpeg);
  response.json({ message: "started" });
});

// Step 9: animate the parallax scenes
app.post("/api/:orientation/docs/:docName/parallax", (request, response) => {
  const { docName, orientation } = request.params;
  const parallaxSceneNames = getSceneNamesForAnimator(docName, orientation, "parallax");
  startJob(getJobName(docName, orientation, "parallax"), pythonPath, ["src/animate_parallax.py", docName, getNarrativePath(docName, orientation), ...parallaxSceneNames, "--orientation", orientation], killLeftoverFfmpeg);
  response.json({ message: "started" });
});

// Step 10: animate the video scenes with Krea
app.post("/api/:orientation/docs/:docName/krea", (request, response) => {
  const { docName, orientation } = request.params;
  const videoSceneNames = getSceneNamesForAnimator(docName, orientation, "video");
  startJob(getJobName(docName, orientation, "krea"), pythonPath, ["src/animate_krea.py", docName, getNarrativePath(docName, orientation), ...videoSceneNames, "--orientation", orientation], killLeftoverFfmpeg);
  response.json({ message: "started" });
});


// Step 11: join every scene clip into the final video (it also adds the subtitles)
app.post("/api/:orientation/docs/:docName/final-video", (request, response) => {
  const { docName, orientation } = request.params;
  startJob(getJobName(docName, orientation, "final-video"), pythonPath, ["src/final_video_generator.py", docName, getNarrativePath(docName, orientation), "--orientation", orientation], killLeftoverFfmpeg);
  response.json({ message: "started" });
});

// Last step: write the YouTube description, skipped if description.md already exists (same as the orchestrator)
app.post("/api/:orientation/docs/:docName/description", (request, response) => {
  const { docName, orientation } = request.params;
  const descriptionOutputPath = getDocFilePath(docName, orientation, "description.md");
  if (fs.existsSync(getFullPath(descriptionOutputPath))) {
    return response.json({ message: "Skipping /youtube-description-maker, " + descriptionOutputPath + " already exists" });
  }
  let descriptionPrompt = "/youtube-description-maker Read the narrative from " + getNarrativePath(docName, orientation) + ".";
  if (orientation === "vertical") {
    descriptionPrompt += " Add --orientation vertical when you run description_attribution_generator.py. Get the chapter times from videos/" + docName + "/vertical/final_video-mobile.en_US.srt and subtract 2.5 seconds instead of 4, because the title cards are shorter.";
  }
  startJob(getJobName(docName, orientation, "description"), claudeCliPath, buildClaudeArguments(docName, orientation, descriptionPrompt));
  response.json({ message: "started" });
});


// ---------- real photos ----------

// The suggestions for every scene, plus which scenes already have a saved real photo
app.get("/api/:orientation/docs/:docName/real-photos", (request, response) => {
  response.json(readRealImageSuggestions(request.params.docName, request.params.orientation));
});

// Keep one photo for a scene: the scene's json in the md is cut down to only that entry (so its caption and attribution are the ones used),
// and the photo is downloaded to images/<doc>/real_photos/scene_N.<ext>
// Body: { sceneNumber, chosenOption: { filename, "search terms", license, attribution, caption, script } }
// For your own photo, filename is the link you pasted
app.post("/api/:orientation/docs/:docName/real-photos/keep", async (request, response) => {
  const { docName, orientation } = request.params;
  const sceneNumber = request.body.sceneNumber;
  const chosenOption = request.body.chosenOption;

  await downloadRealPhoto(docName, orientation, sceneNumber, chosenOption.filename);

  const suggestions = readRealImageSuggestions(docName, orientation);
  const sceneSection = suggestions.sceneSections.find((section) => section.sceneNumber === sceneNumber);
  sceneSection.options = [chosenOption];
  writeRealImageSuggestions(docName, orientation, suggestions);
  response.json({ message: "saved" });
});

// This scene doesn't need a real photo: remove its section from the md and any photo saved for it
app.post("/api/:orientation/docs/:docName/real-photos/delete", (request, response) => {
  const { docName, orientation } = request.params;
  const sceneNumber = request.body.sceneNumber;

  const suggestions = readRealImageSuggestions(docName, orientation);
  suggestions.sceneSections = suggestions.sceneSections.filter((section) => section.sceneNumber !== sceneNumber);
  writeRealImageSuggestions(docName, orientation, suggestions);
  removeRealPhoto(docName, orientation, sceneNumber);
  response.json({ message: "deleted" });
});


app.listen(4000, () => {
  console.log("video-studio server running on http://localhost:4000, content folder: " + contentFolder);
});
