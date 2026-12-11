// Bridge server between the video-studio React app and the documentary pipeline
// It runs the exact same claude skill commands and python scripts (with the same arguments) as src/orchestrator.py,
// serves the generated files (images, audio, videos, md) to the browser, and saves the few json files the user fills in
// (animation_scenes_type.json, focal_coords.json) plus the chosen real photos.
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
const parallelSkills = [
  { skillName: "/real-image-suggester", outputFileName: "real_images_suggestions.md" },
  { skillName: "/youtube-thumbnail-prompt", outputFileName: "thumbnail-prompt.md" },
  { skillName: "/titles-json-maker", outputFileName: "titles.json" },
  { skillName: "/model_lookup_suggester", outputFileName: "model_suggestions.md" },
];

// Every running or finished step, keyed by "docName/stepName", holds { status: "running" | "done" | "failed", logLines: [] }
const jobsByName = {};

const app = express();
app.use(express.json());

// Serve every file in documentary-content (images, audio, videos, inputs) so the browser can show them, e.g. /files/images/elec/scene_1.png
app.use("/files", express.static(contentFolder));


// ---------- helpers that build the same paths and commands as the orchestrator ----------

// inputs/<docName>, relative to documentary-content like in the orchestrator
function getDocFolder(docName) {
  return "inputs/" + docName;
}

// inputs/<docName>/narrative.md
function getNarrativePath(docName) {
  return getDocFolder(docName) + "/narrative.md";
}

// Same note the orchestrator adds to every skill prompt so the skill doesn't stop to ask questions
function getNoQuestionsNote(docName) {
  return " You are running non-interactively with no user to answer questions. Do not ask anything. The doc name is " + docName + ". Overwrite any existing output files without asking. We are inside the documentary-content folder, so the doc folder is " + getDocFolder(docName) + "/.";
}

// Same claude command as build_claude_command in the orchestrator
function buildClaudeArguments(docName, skillPrompt) {
  // stream-json (with --verbose) prints every message and tool call as it happens, instead of only the final answer
  return ["-p", skillPrompt + getNoQuestionsNote(docName), "--allowedTools", claudeAllowedTools, "--output-format", "stream-json", "--verbose"];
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

// Finds the file for a scene in a folder no matter its extension, e.g. audio/elec/scene_3.mp3 -> "scene_3.mp3"
function findSceneFile(fileNames, sceneNumber) {
  return fileNames.find((fileName) => fileName.startsWith("scene_" + sceneNumber + ".")) || null;
}

// Splits narrative.md into scenes the same way image_generator.py does, returns [{ sceneNumber, scriptText }]
function readScenes(docName) {
  const fullNarrativePath = getFullPath(getNarrativePath(docName));
  if (!fs.existsSync(fullNarrativePath)) {
    return [];
  }
  const narrativeText = fs.readFileSync(fullNarrativePath, "utf8");
  const sceneBlocks = narrativeText.split(/^(?:#+ )?scene #/im).slice(1);
  return sceneBlocks.map((sceneBlock) => {
    const sceneNumber = parseInt(sceneBlock.match(/\d+/)[0]);
    const scriptMatch = sceneBlock.match(/^(?:[*-] )?script: (.+)/im);
    return { sceneNumber: sceneNumber, scriptText: scriptMatch ? scriptMatch[1] : "" };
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
function getSceneNamesForAnimator(docName, animatorKey) {
  const animationScenes = readJsonFile(getDocFolder(docName) + "/animation_scenes_type.json");
  return animationScenes[animatorKey].map((sceneEntry) => "scene_" + String(sceneEntry).replace("scene_", ""));
}


// ---------- real_images_suggestions.md reading and writing ----------

// Splits real_images_suggestions.md into its header and one section per "## Scene N"
// Returns { headerText, sceneSections: [{ sceneNumber, options: [ ...json entries ] }] }
function readRealImageSuggestions(docName) {
  const suggestionsPath = getFullPath(getDocFolder(docName) + "/real_images_suggestions.md");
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
function writeRealImageSuggestions(docName, suggestions) {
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
  fs.writeFileSync(getFullPath(getDocFolder(docName) + "/real_images_suggestions.md"), suggestionsText);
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
function removeRealPhoto(docName, sceneNumber) {
  const realPhotosFolder = "images/" + docName + "/real_photos";
  const existingPhoto = findSceneFile(listFolder(realPhotosFolder), sceneNumber);
  if (existingPhoto) {
    fs.unlinkSync(getFullPath(realPhotosFolder + "/" + existingPhoto));
  }
}

// Downloads the chosen photo into images/<doc>/real_photos/scene_N.<ext>, where the animators look for it
async function downloadRealPhoto(docName, sceneNumber, filenameOrLink) {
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

  const realPhotosFolder = "images/" + docName + "/real_photos";
  fs.mkdirSync(getFullPath(realPhotosFolder), { recursive: true });
  removeRealPhoto(docName, sceneNumber);
  fs.writeFileSync(getFullPath(realPhotosFolder + "/scene_" + sceneNumber + fileExtension), imageBytes);
}


// ---------- status ----------

// Everything the web app needs to draw every module for one doc
app.get("/api/docs/:docName/status", (request, response) => {
  const docName = request.params.docName;
  const docFolder = getDocFolder(docName);
  const docFolderFiles = listFolder(docFolder);

  // Jobs for this doc, keyed by step name
  const docJobs = {};
  for (const jobName of Object.keys(jobsByName)) {
    if (jobName.startsWith(docName + "/")) {
      docJobs[jobName.replace(docName + "/", "")] = jobsByName[jobName];
    }
  }

  // Which of the 4 parallel skill outputs exist
  const skillOutputs = parallelSkills.map((skill) => ({
    skillName: skill.skillName,
    outputFileName: skill.outputFileName,
    outputExists: docFolderFiles.includes(skill.outputFileName),
  }));

  // Every scene with the files that exist for it
  const imageFiles = listFolder("images/" + docName);
  const audioFiles = listFolder("audio/" + docName);
  const clipFiles = listFolder("videos/" + docName + "/animated_narrated_clips");
  const realPhotoFiles = listFolder("images/" + docName + "/real_photos");
  const scenes = readScenes(docName).map((scene) => ({
    sceneNumber: scene.sceneNumber,
    scriptText: scene.scriptText,
    imageFile: findSceneFile(imageFiles, scene.sceneNumber),
    audioFile: findSceneFile(audioFiles, scene.sceneNumber),
    clipFile: findSceneFile(clipFiles, scene.sceneNumber),
    realPhotoFile: findSceneFile(realPhotoFiles, scene.sceneNumber),
  }));

  response.json({
    docFolderExists: fs.existsSync(getFullPath(docFolder)),
    narrativeExists: docFolderFiles.includes("narrative.md"),
    skillOutputs: skillOutputs,
    scenes: scenes,
    animationScenes: readJsonFile(docFolder + "/animation_scenes_type.json"),
    focalCoords: readJsonFile(docFolder + "/focal_coords.json"),
    finalVideoExists: fs.existsSync(getFullPath("videos/" + docName + "/final_video.mp4")),
    descriptionExists: docFolderFiles.includes("description.txt"),
    jobs: docJobs,
  });
});

// Reads one text file from the doc folder (the skill outputs), e.g. /api/docs/elec/text/titles.json
app.get("/api/docs/:docName/text/:fileName", (request, response) => {
  const textFilePath = getFullPath(getDocFolder(request.params.docName) + "/" + request.params.fileName);
  response.json({ text: fs.existsSync(textFilePath) ? fs.readFileSync(textFilePath, "utf8") : "" });
});


// ---------- pipeline steps (same commands and arguments as the orchestrator) ----------

// Step 1: write the storyboard narrative and save it to narrative.md
app.post("/api/docs/:docName/storyboard", (request, response) => {
  const docName = request.params.docName;
  const videoTopic = request.body.videoTopic || "";
  fs.mkdirSync(getFullPath(getDocFolder(docName)), { recursive: true });

  // Skip the storyboard if narrative.md already exists
  if (fs.existsSync(getFullPath(getNarrativePath(docName)))) {
    return response.json({ message: "Skipping /documentary-storyboard, " + getNarrativePath(docName) + " already exists" });
  }

  const storyboardPrompt = "/documentary-storyboard Topic: " + videoTopic + ". Save the numbered scenes (only the scenes, in the skill's scene format) to " + getNarrativePath(docName) + ".";
  startJob(docName + "/storyboard", claudeCliPath, buildClaudeArguments(docName, storyboardPrompt));
  response.json({ message: "started" });
});

// Step 2: run the 4 skills at the same time, each only if its output doesn't exist yet
app.post("/api/docs/:docName/skills", (request, response) => {
  const docName = request.params.docName;
  for (const skill of parallelSkills) {
    if (fs.existsSync(getFullPath(getDocFolder(docName) + "/" + skill.outputFileName))) {
      continue;
    }
    const skillPrompt = skill.skillName + " Read the narrative from " + getNarrativePath(docName) + ".";
    startJob(docName + "/" + skill.skillName, claudeCliPath, buildClaudeArguments(docName, skillPrompt));
  }
  response.json({ message: "started" });
});

// Step 3: make the scene images
app.post("/api/docs/:docName/images", (request, response) => {
  const docName = request.params.docName;
  startJob(docName + "/images", pythonPath, ["src/image_generator.py", docName, getNarrativePath(docName)]);
  response.json({ message: "started" });
});

// Step 4: save which animator makes each scene, in the format the orchestrator and animators read
// Body: { parallax: [2, 5], video: [1], threejs: [3] } ("render" is kept as an empty list since the Blender steps are off)
app.post("/api/docs/:docName/animation-scenes", (request, response) => {
  const docName = request.params.docName;
  const animationScenes = {
    parallax: request.body.parallax,
    video: request.body.video,
    render: [],
    threejs: request.body.threejs,
  };
  fs.writeFileSync(getFullPath(getDocFolder(docName) + "/animation_scenes_type.json"), JSON.stringify(animationScenes, null, 4));
  response.json({ message: "saved" });
});

// Step 5: save the focal points clicked in the web app, same format image_coords_extractor.py writes: { "scene_1": { "x": 1121, "y": 1109 } }
app.post("/api/docs/:docName/focal-coords", (request, response) => {
  const docName = request.params.docName;
  fs.writeFileSync(getFullPath(getDocFolder(docName) + "/focal_coords.json"), JSON.stringify(request.body, null, 4));
  response.json({ message: "saved" });
});

// Step 6: make the narration audio for every scene
app.post("/api/docs/:docName/narration", (request, response) => {
  const docName = request.params.docName;
  startJob(docName + "/narration", pythonPath, ["src/narration_voice_generator.py", docName, getNarrativePath(docName)]);
  response.json({ message: "started" });
});

// Step 7: make the narrated Three.js clips
app.post("/api/docs/:docName/threejs", (request, response) => {
  const docName = request.params.docName;
  startJob(docName + "/threejs", pythonPath, ["src/threejs_scene_renderer.py", docName], killLeftoverFfmpeg);
  response.json({ message: "started" });
});

// Step 8: animate the parallax scenes
app.post("/api/docs/:docName/parallax", (request, response) => {
  const docName = request.params.docName;
  const parallaxSceneNames = getSceneNamesForAnimator(docName, "parallax");
  startJob(docName + "/parallax", pythonPath, ["src/animate_parallax.py", docName, getNarrativePath(docName), ...parallaxSceneNames], killLeftoverFfmpeg);
  response.json({ message: "started" });
});

// Step 9: animate the video scenes with Krea
app.post("/api/docs/:docName/krea", (request, response) => {
  const docName = request.params.docName;
  const videoSceneNames = getSceneNamesForAnimator(docName, "video");
  startJob(docName + "/krea", pythonPath, ["src/animate_krea.py", docName, getNarrativePath(docName), ...videoSceneNames], killLeftoverFfmpeg);
  response.json({ message: "started" });
});


// Step 10: join every scene clip into the final video (it also adds the subtitles)
app.post("/api/docs/:docName/final-video", (request, response) => {
  const docName = request.params.docName;
  startJob(docName + "/final-video", pythonPath, ["src/final_video_generator.py", docName, getNarrativePath(docName)], killLeftoverFfmpeg);
  response.json({ message: "started" });
});

// Last step: write the YouTube description, skipped if description.txt already exists (same as the orchestrator)
app.post("/api/docs/:docName/description", (request, response) => {
  const docName = request.params.docName;
  const descriptionOutputPath = getDocFolder(docName) + "/description.txt";
  if (fs.existsSync(getFullPath(descriptionOutputPath))) {
    return response.json({ message: "Skipping /youtube-description-maker, " + descriptionOutputPath + " already exists" });
  }
  const descriptionPrompt = "/youtube-description-maker Read the narrative from " + getNarrativePath(docName) + ".";
  startJob(docName + "/description", claudeCliPath, buildClaudeArguments(docName, descriptionPrompt));
  response.json({ message: "started" });
});


// ---------- real photos ----------

// The suggestions for every scene, plus which scenes already have a saved real photo
app.get("/api/docs/:docName/real-photos", (request, response) => {
  response.json(readRealImageSuggestions(request.params.docName));
});

// Keep one photo for a scene: the scene's json in the md is cut down to only that entry (so its caption and attribution are the ones used),
// and the photo is downloaded to images/<doc>/real_photos/scene_N.<ext>
// Body: { sceneNumber, chosenOption: { filename, "search terms", license, attribution, caption, script } }
// For your own photo, filename is the link you pasted
app.post("/api/docs/:docName/real-photos/keep", async (request, response) => {
  const docName = request.params.docName;
  const sceneNumber = request.body.sceneNumber;
  const chosenOption = request.body.chosenOption;

  await downloadRealPhoto(docName, sceneNumber, chosenOption.filename);

  const suggestions = readRealImageSuggestions(docName);
  const sceneSection = suggestions.sceneSections.find((section) => section.sceneNumber === sceneNumber);
  sceneSection.options = [chosenOption];
  writeRealImageSuggestions(docName, suggestions);
  response.json({ message: "saved" });
});

// This scene doesn't need a real photo: remove its section from the md and any photo saved for it
app.post("/api/docs/:docName/real-photos/delete", (request, response) => {
  const docName = request.params.docName;
  const sceneNumber = request.body.sceneNumber;

  const suggestions = readRealImageSuggestions(docName);
  suggestions.sceneSections = suggestions.sceneSections.filter((section) => section.sceneNumber !== sceneNumber);
  writeRealImageSuggestions(docName, suggestions);
  removeRealPhoto(docName, sceneNumber);
  response.json({ message: "deleted" });
});


app.listen(4000, () => {
  console.log("video-studio server running on http://localhost:4000, content folder: " + contentFolder);
});
