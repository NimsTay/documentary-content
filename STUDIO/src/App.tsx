// Main page of video-studio: one module per step of the documentary pipeline, in the order they run
// The page asks the server for the doc's status every few seconds, and each module unlocks when the steps before it are done
import { useEffect, useState } from "react";
import { getJson, postJson, getFileUrl } from "./api";
import type { DocStatus, AnimatorKey } from "./types";
import StepSection from "./components/StepSection";
import JobProgress from "./components/JobProgress";
import SkillOutputs from "./components/SkillOutputs";
import NarrativeViewer from "./components/NarrativeViewer";
import ImageGallery from "./components/ImageGallery";
import AnimationTypePicker from "./components/AnimationTypePicker";
import FocalPointPicker from "./components/FocalPointPicker";
import NarrationPlayer from "./components/NarrationPlayer";
import RealPhotosPicker from "./components/RealPhotosPicker";
import VideoGallery from "./components/VideoGallery";

// How often the page asks the server for the latest status
const statusRefreshMilliseconds = 3000;

export default function App() {
  // What is typed in the doc name box, and the doc name once "Open" is clicked
  const [docNameInput, setDocNameInput] = useState("");
  const [docName, setDocName] = useState("");
  // The story description sent to /documentary-storyboard
  const [storyDescription, setStoryDescription] = useState("");
  // Everything the server knows about this doc (see /api/docs/:docName/status in server.js)
  const [docStatus, setDocStatus] = useState<DocStatus | null>(null);
  // Message shown when the server could not give the doc's status, empty when there is no problem
  const [docStatusError, setDocStatusError] = useState("");
  // Which page is shown: "studio" (all the steps) or "realPhotos" (pick the real photo of each scene)
  const [currentPage, setCurrentPage] = useState<"studio" | "realPhotos">("studio");

  // Ask the server for the status right away and then every few seconds
  function refreshStatus() {
    getJson<DocStatus>("/api/docs/" + docName + "/status")
      .then((status) => {
        setDocStatus(status);
        setDocStatusError("");
      })
      .catch((error: Error) => setDocStatusError("Could not load the doc status: " + error.message));
  }
  useEffect(() => {
    if (docName === "") {
      return;
    }
    refreshStatus();
    const refreshTimer = setInterval(refreshStatus, statusRefreshMilliseconds);
    return () => clearInterval(refreshTimer);
  }, [docName]);

  // Starts one pipeline step on the server, e.g. startStep("images")
  function startStep(stepName: string, body?: object) {
    postJson("/api/docs/" + docName + "/" + stepName, body).then(refreshStatus);
  }

  // ---------- doc name box (always shown) ----------
  const docNameBox = (
    <div className="doc-name-box">
      <h1>Video Studio</h1>
      <input placeholder="doc name, e.g. elec" value={docNameInput} onChange={(event) => setDocNameInput(event.target.value.trim())} />
      <button onClick={() => { setDocStatus(null); setDocStatusError(""); setDocName(docNameInput); }}>Open</button>
      {docStatusError !== "" && <p className="error-message">{docStatusError}</p>}
    </div>
  );

  if (docName === "" || docStatus === null) {
    return <div className="page">{docNameBox}</div>;
  }

  // ---------- what is done so far, used to unlock the modules ----------
  const scenes = docStatus.scenes;
  const jobs = docStatus.jobs;
  const sceneCount = scenes.length;
  const imagesDoneCount = scenes.filter((scene) => scene.imageFile).length;
  const audioDoneCount = scenes.filter((scene) => scene.audioFile).length;
  const allSkillOutputsExist = docStatus.skillOutputs.every((skillOutput) => skillOutput.outputExists);
  const realImageSuggestionsExist = docStatus.skillOutputs.find((skillOutput) => skillOutput.outputFileName === "real_images_suggestions.md")!.outputExists;
  const allImagesDone = sceneCount > 0 && imagesDoneCount === sceneCount;
  const allAudioDone = sceneCount > 0 && audioDoneCount === sceneCount;

  // Every scene must have an animator picked and saved before the next steps
  const animationScenes = docStatus.animationScenes;
  const scenesWithAnimator = animationScenes ? [...animationScenes.parallax, ...animationScenes.video, ...(animationScenes.threejs || [])] : [];
  const animationTypesDone = sceneCount > 0 && scenesWithAnimator.length >= sceneCount;

  // Every scene image must have a focal point saved
  const focalCoords = docStatus.focalCoords || {};
  const focalPointsDone = allImagesDone && scenes.every((scene) => focalCoords["scene_" + scene.sceneNumber]);

  // Scene numbers for each animator (the json can hold 7 or "scene_7"), used for the video progress and galleries
  function getAnimatorSceneNumbers(animatorKey: AnimatorKey): number[] {
    if (!animationScenes || !animationScenes[animatorKey]) {
      return [];
    }
    return animationScenes[animatorKey]!.map((sceneEntry) => parseInt(String(sceneEntry).replace("scene_", "")));
  }
  function getAnimatorScenes(animatorKey: AnimatorKey) {
    const animatorSceneNumbers = getAnimatorSceneNumbers(animatorKey);
    return scenes.filter((scene) => animatorSceneNumbers.includes(scene.sceneNumber));
  }
  const threejsScenes = getAnimatorScenes("threejs");
  const parallaxScenes = getAnimatorScenes("parallax");
  const kreaScenes = getAnimatorScenes("video");

  // Video steps share the same lock: narration audio and focal points must be done
  const videoStepsLocked = !(allAudioDone && focalPointsDone);

  // The final video needs a finished clip for every scene
  const clipsDoneCount = scenes.filter((scene) => scene.clipFile).length;
  const allClipsDone = sceneCount > 0 && clipsDoneCount === sceneCount;

  // Buttons to switch pages, the real photos page opens as soon as real_images_suggestions.md exists, so photos can be picked while the scene images are still generating
  const pageTabs = realImageSuggestionsExist && (
    <div className="page-tabs">
      <button disabled={currentPage === "studio"} onClick={() => setCurrentPage("studio")}>Studio steps</button>
      <button disabled={currentPage === "realPhotos"} onClick={() => setCurrentPage("realPhotos")}>Real photos</button>
    </div>
  );

  if (currentPage === "realPhotos" && realImageSuggestionsExist) {
    return (
      <div className="page">
        {docNameBox}
        {pageTabs}
        <RealPhotosPicker docName={docName} scenes={scenes} />
      </div>
    );
  }

  return (
    <div className="page">
      {docNameBox}
      {pageTabs}

      <StepSection stepNumber={1} title="Storyboard (/documentary-storyboard)" isDone={docStatus.narrativeExists} isLocked={false}>
        {docStatus.narrativeExists ? (
          <div>
            <p>narrative.md exists for {docName}, {sceneCount} scenes.</p>
            {/* Collapsible view of the narrative, shown once step 1 is done */}
            <NarrativeViewer docName={docName} />
          </div>
        ) : (
          <div>
            <textarea rows={5} placeholder="Describe the story for the documentary" value={storyDescription} onChange={(event) => setStoryDescription(event.target.value)} />
            <button onClick={() => startStep("storyboard", { videoTopic: storyDescription })}>Write storyboard</button>
          </div>
        )}
        <JobProgress job={jobs["storyboard"]} />
      </StepSection>

      <StepSection stepNumber={2} title="Parallel skills" isDone={allSkillOutputsExist} isLocked={!docStatus.narrativeExists} lockedReason="Needs narrative.md">
        <button onClick={() => startStep("skills")}>Run skills</button>
        {docStatus.skillOutputs.map((skillOutput) => (
          <div key={skillOutput.skillName} className="skill-row">
            <strong>{skillOutput.skillName}</strong> → {skillOutput.outputFileName} {skillOutput.outputExists ? "✅" : ""}
            <JobProgress job={jobs[skillOutput.skillName]} />
          </div>
        ))}
      </StepSection>

      <StepSection stepNumber={3} title="Skill outputs" isDone={allSkillOutputsExist} isLocked={!docStatus.narrativeExists} lockedReason="Needs narrative.md">
        <SkillOutputs docName={docName} skillOutputs={docStatus.skillOutputs} />
      </StepSection>

      <StepSection stepNumber={4} title="Scene images (image_generator.py)" isDone={allImagesDone} isLocked={!docStatus.narrativeExists} lockedReason="Needs narrative.md">
        <button onClick={() => startStep("images")}>Generate images</button>
        <JobProgress job={jobs["images"]} doneCount={imagesDoneCount} totalCount={sceneCount} />
        <ImageGallery docName={docName} scenes={scenes} />
      </StepSection>

      <StepSection stepNumber={5} title="Animation type per scene (animation_scenes_type.json)" isDone={animationTypesDone} isLocked={!allImagesDone} lockedReason="Needs every scene image">
        <AnimationTypePicker docName={docName} scenes={scenes} animationScenes={animationScenes} onSaved={refreshStatus} />
      </StepSection>

      <StepSection stepNumber={6} title="Focal points (focal_coords.json)" isDone={focalPointsDone} isLocked={!animationTypesDone} lockedReason="Pick and save an animation type for every scene first">
        <FocalPointPicker docName={docName} scenes={scenes} savedFocalCoords={focalCoords} onSaved={refreshStatus} />
      </StepSection>

      <StepSection stepNumber={7} title="Narration audio (narration_voice_generator.py)" isDone={allAudioDone} isLocked={!focalPointsDone} lockedReason="Needs a focal point for every scene">
        <button onClick={() => startStep("narration")}>Generate narration</button>
        <JobProgress job={jobs["narration"]} doneCount={audioDoneCount} totalCount={sceneCount} />
        <NarrationPlayer docName={docName} scenes={scenes} />
      </StepSection>

      <StepSection stepNumber={9} title="Three.js clips (threejs_scene_renderer.py)" isDone={threejsScenes.length > 0 && threejsScenes.every((scene) => scene.clipFile)} isLocked={videoStepsLocked} lockedReason="Needs narration audio and focal points">
        <button onClick={() => startStep("threejs")}>Render Three.js scenes</button>
        <JobProgress job={jobs["threejs"]} doneCount={threejsScenes.filter((scene) => scene.clipFile).length} totalCount={threejsScenes.length} />
        <VideoGallery docName={docName} scenes={threejsScenes} />
      </StepSection>

      <StepSection stepNumber={10} title="Parallax clips (animate_parallax.py)" isDone={parallaxScenes.length > 0 && parallaxScenes.every((scene) => scene.clipFile)} isLocked={videoStepsLocked} lockedReason="Needs narration audio and focal points">
        <button onClick={() => startStep("parallax")}>Animate parallax scenes</button>
        <JobProgress job={jobs["parallax"]} doneCount={parallaxScenes.filter((scene) => scene.clipFile).length} totalCount={parallaxScenes.length} />
        <VideoGallery docName={docName} scenes={parallaxScenes} />
      </StepSection>

      <StepSection stepNumber={11} title="Krea video clips (animate_krea.py)" isDone={kreaScenes.length > 0 && kreaScenes.every((scene) => scene.clipFile)} isLocked={videoStepsLocked} lockedReason="Needs narration audio and focal points">
        <button onClick={() => startStep("krea")}>Animate Krea scenes</button>
        <JobProgress job={jobs["krea"]} doneCount={kreaScenes.filter((scene) => scene.clipFile).length} totalCount={kreaScenes.length} />
        <VideoGallery docName={docName} scenes={kreaScenes} />
      </StepSection>

      <StepSection stepNumber={12} title="Final video (final_video_generator.py)" isDone={docStatus.finalVideoExists} isLocked={!allClipsDone} lockedReason={"Needs a clip for every scene (" + clipsDoneCount + " / " + sceneCount + " made)"}>
        <button onClick={() => startStep("final-video")}>Make final video</button>
        <JobProgress job={jobs["final-video"]} />
        {/* The job status is added to the link so the player loads the new file once a re-render finishes */}
        {docStatus.finalVideoExists && <video className="final-video" src={getFileUrl("videos", docName, "final_video.mp4") + "?v=" + (jobs["final-video"] ? jobs["final-video"].status : "")} controls />}
      </StepSection>

      <StepSection stepNumber={13} title="YouTube description (/youtube-description-maker)" isDone={docStatus.descriptionExists} isLocked={!docStatus.finalVideoExists} lockedReason="Needs the final video">
        <button onClick={() => startStep("description")}>Write description</button>
        <JobProgress job={jobs["description"]} />
        <SkillOutputs docName={docName} skillOutputs={[{ skillName: "/youtube-description-maker", outputFileName: "description.txt", outputExists: docStatus.descriptionExists }]} />
      </StepSection>
    </div>
  );
}
