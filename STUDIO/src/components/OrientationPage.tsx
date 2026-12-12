// One full page of the studio for one orientation (horizontal or vertical), with two tabs:
// - Studio steps: one module per step of the documentary pipeline, in the order they run
// - Real photos: pick the real photo of each scene
// The page asks the server for the doc's status every few seconds, and each module unlocks when the steps before it are done
import { useEffect, useState } from "react";
import { getJson, postJson, getFileUrl, getDocApiUrl, addFileSuffix } from "../api";
import type { DocStatus, AnimatorKey, Orientation, Step } from "../types";
import StepSection from "./StepSection";
import StepClock from "./StepClock";
import JobProgress from "./JobProgress";
import SkillOutputs from "./SkillOutputs";
import NarrativeViewer from "./NarrativeViewer";
import ImageGallery from "./ImageGallery";
import AnimationTypePicker from "./AnimationTypePicker";
import FocalPointPicker from "./FocalPointPicker";
import NarrationPlayer from "./NarrationPlayer";
import RealPhotosPicker from "./RealPhotosPicker";
import VideoGallery from "./VideoGallery";

// How often the page asks the server for the latest status
const statusRefreshMilliseconds = 3000;

type OrientationPageProps = {
  docName: string;
  orientation: Orientation;
};

export default function OrientationPage({ docName, orientation }: OrientationPageProps) {
  // The story description sent to the storyboard skill
  const [storyDescription, setStoryDescription] = useState("");
  // Everything the server knows about this doc (see /api/:orientation/docs/:docName/status in server.js)
  const [docStatus, setDocStatus] = useState<DocStatus | null>(null);
  // Message shown when the server could not give the doc's status, empty when there is no problem
  const [docStatusError, setDocStatusError] = useState("");
  // Which tab is shown: "studio" (all the steps) or "realPhotos" (pick the real photo of each scene)
  const [currentTab, setCurrentTab] = useState<"studio" | "realPhotos">("studio");

  const docApiUrl = getDocApiUrl(orientation, docName);

  // Ask the server for the status right away and then every few seconds
  function refreshStatus() {
    getJson<DocStatus>(docApiUrl + "/status")
      .then((status) => {
        setDocStatus(status);
        setDocStatusError("");
      })
      .catch((error: Error) => setDocStatusError("Could not load the doc status: " + error.message));
  }
  useEffect(() => {
    refreshStatus();
    const refreshTimer = setInterval(refreshStatus, statusRefreshMilliseconds);
    return () => clearInterval(refreshTimer);
  }, []);

  // Starts one pipeline step on the server, e.g. startStep("images")
  function startStep(stepName: string, body?: object) {
    postJson(docApiUrl + "/" + stepName, body).then(refreshStatus);
  }

  const errorMessage = docStatusError !== "" && <p className="error-message">{docStatusError}. Check that the server on port 4000 is running, and restart npm start if it was updated.</p>;

  if (docStatus === null) {
    return <div className="empty-message">{errorMessage || "Loading " + docName + "..."}</div>;
  }

  // ---------- what is done so far, used to unlock the modules ----------
  const scenes = docStatus.scenes;
  const jobs = docStatus.jobs;
  const sceneCount = scenes.length;
  const imagesDoneCount = scenes.filter((scene) => scene.imageFile).length;
  const audioDoneCount = scenes.filter((scene) => scene.audioFile).length;
  const allSkillOutputsExist = docStatus.skillOutputs.every((skillOutput) => skillOutput.outputExists);
  const realImageSuggestionsExist = docStatus.skillOutputs.find((skillOutput) => skillOutput.skillName === "/real-image-suggester")!.outputExists;
  const allImagesDone = sceneCount > 0 && imagesDoneCount === sceneCount;
  const allAudioDone = sceneCount > 0 && audioDoneCount === sceneCount;

  // Every scene with a Threejs-prompt must have its animation. A doc with no prompts is never "done", but it doesn't lock the next step
  const threejsPromptScenes = scenes.filter((scene) => scene.hasThreejsPrompt);
  const threejsHtmlDoneCount = threejsPromptScenes.filter((scene) => scene.threejsFile).length;
  const noThreejsHtmlMissing = threejsHtmlDoneCount === threejsPromptScenes.length;
  const allThreejsHtmlDone = threejsPromptScenes.length > 0 && noThreejsHtmlMissing;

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
  const videoStepsLockedReason = "Needs narration audio and focal points";

  // The final video needs a finished clip for every scene
  const clipsDoneCount = scenes.filter((scene) => scene.clipFile).length;
  const allClipsDone = sceneCount > 0 && clipsDoneCount === sceneCount;

  // File names shown on the page, they end with -mobile on the vertical page
  const narrativeFileName = addFileSuffix("narrative.md", orientation);
  const descriptionFileName = addFileSuffix("description.txt", orientation);
  const finalVideoFileName = addFileSuffix("final_video.mp4", orientation);
  const storyboardSkillName = orientation === "vertical" ? "/documentary-storyboard-vertical" : "/documentary-storyboard";

  // Did the last run of any of these jobs fail? Used to turn the step's number red
  function hasJobFailed(jobNames: string[]): boolean {
    return jobNames.some((jobName) => jobs[jobName] && jobs[jobName].status === "failed");
  }

  // ---------- every step, in the order they run. Also used by the clock and the step list on the side ----------
  const storyboardStep: Step = { stepNumber: 1, title: "Storyboard", toolName: storyboardSkillName, isDone: docStatus.narrativeExists, hasFailed: hasJobFailed(["storyboard"]), isLocked: false };
  const skillsStep: Step = { stepNumber: 2, title: "Parallel skills", toolName: "4 skills at once", isDone: allSkillOutputsExist, hasFailed: hasJobFailed([...docStatus.skillOutputs.map((skillOutput) => skillOutput.skillName)]), isLocked: !docStatus.narrativeExists, lockedReason: "Needs " + narrativeFileName };
  const skillOutputsStep: Step = { stepNumber: 3, title: "Skill outputs", toolName: "read the results", isDone: allSkillOutputsExist, hasFailed: false, isLocked: !docStatus.narrativeExists, lockedReason: "Needs " + narrativeFileName };
  const imagesStep: Step = { stepNumber: 4, title: "Scene images", toolName: "image_generator.py", isDone: allImagesDone, hasFailed: hasJobFailed(["images"]), isLocked: !docStatus.narrativeExists, lockedReason: "Needs " + narrativeFileName };
  const narrationStep: Step = { stepNumber: 5, title: "Narration", toolName: "narration_voice_generator.py", isDone: allAudioDone, hasFailed: hasJobFailed(["narration"]), isLocked: !docStatus.narrativeExists, lockedReason: "Needs " + narrativeFileName };
  const threejsHtmlStep: Step = { stepNumber: 6, title: "Three.js animations", toolName: "/threejs-animation-maker", isDone: allThreejsHtmlDone, hasFailed: hasJobFailed(["threejs-html"]), isLocked: !allAudioDone, lockedReason: "Needs narration for every scene, so each animation gets the right length" };
  const animationTypesStep: Step = { stepNumber: 7, title: "Animation types", toolName: addFileSuffix("animation_scenes_type.json", orientation), isDone: animationTypesDone, hasFailed: false, isLocked: !allImagesDone || !(noThreejsHtmlMissing || animationTypesDone), lockedReason: "Needs every scene image and Three.js animation" };
  const focalPointsStep: Step = { stepNumber: 8, title: "Focal points", toolName: addFileSuffix("focal_coords.json", orientation), isDone: focalPointsDone, hasFailed: false, isLocked: !animationTypesDone, lockedReason: "Pick and save an animation type for every scene first" };
  const threejsStep: Step = { stepNumber: 9, title: "Three.js clips", toolName: "threejs_scene_renderer.py", isDone: threejsScenes.length > 0 && threejsScenes.every((scene) => scene.clipFile), hasFailed: hasJobFailed(["threejs"]), isLocked: videoStepsLocked, lockedReason: videoStepsLockedReason };
  const parallaxStep: Step = { stepNumber: 10, title: "Parallax clips", toolName: "animate_parallax.py", isDone: parallaxScenes.length > 0 && parallaxScenes.every((scene) => scene.clipFile), hasFailed: hasJobFailed(["parallax"]), isLocked: videoStepsLocked, lockedReason: videoStepsLockedReason };
  const kreaStep: Step = { stepNumber: 11, title: "Krea clips", toolName: "animate_krea.py", isDone: kreaScenes.length > 0 && kreaScenes.every((scene) => scene.clipFile), hasFailed: hasJobFailed(["krea"]), isLocked: videoStepsLocked, lockedReason: videoStepsLockedReason };
  const finalVideoStep: Step = { stepNumber: 12, title: "Final video", toolName: "final_video_generator.py", isDone: docStatus.finalVideoExists, hasFailed: hasJobFailed(["final-video"]), isLocked: !allClipsDone, lockedReason: "Needs a clip for every scene (" + clipsDoneCount + " / " + sceneCount + " made)" };
  const descriptionStep: Step = { stepNumber: 13, title: "YouTube description", toolName: "/youtube-description-maker", isDone: docStatus.descriptionExists, hasFailed: hasJobFailed(["description"]), isLocked: !docStatus.finalVideoExists, lockedReason: "Needs the final video" };
  const allSteps = [storyboardStep, skillsStep, skillOutputsStep, imagesStep, narrationStep, threejsHtmlStep, animationTypesStep, focalPointsStep, threejsStep, parallaxStep, kreaStep, finalVideoStep, descriptionStep];

  // ---------- the real photos tab ----------
  // It opens as soon as the real image suggestions exist, so photos can be picked while the scene images are still generating
  const realPhotosTab = realImageSuggestionsExist ? (
    <RealPhotosPicker docName={docName} orientation={orientation} scenes={scenes} />
  ) : (
    <p>No photo suggestions yet. Run step 2 (Parallel skills) and they will show up here.</p>
  );

  // ---------- the studio steps tab ----------
  const studioTab = (
    <div className="studio-layout">
      <aside className="step-index">
        <StepClock steps={allSteps} />
        <ol>
          {allSteps.map((step) => (
            <li key={step.stepNumber} className={step.isDone ? "done" : ""}>
              <a href={"#step-" + step.stepNumber}>{step.title}</a>
            </li>
          ))}
        </ol>
      </aside>

      <main>
        <StepSection step={storyboardStep}>
          {docStatus.narrativeExists ? (
            <div>
              <p>{narrativeFileName} exists for {docName}, {sceneCount} scenes.</p>
              {/* Collapsible view of the narrative, shown once step 1 is done */}
              <NarrativeViewer docName={docName} orientation={orientation} />
            </div>
          ) : (
            <div>
              <label htmlFor="story-description">What is the story about?</label>
              <textarea id="story-description" rows={5} placeholder="Describe the story for the documentary" value={storyDescription} onChange={(event) => setStoryDescription(event.target.value)} />
              <button onClick={() => startStep("storyboard", { videoTopic: storyDescription })}>Write storyboard</button>
            </div>
          )}
          <JobProgress job={jobs["storyboard"]} />
        </StepSection>

        <StepSection step={skillsStep}>
          <button onClick={() => startStep("skills")}>Run skills</button>
          {docStatus.skillOutputs.map((skillOutput) => (
            <div key={skillOutput.skillName} className="skill-row">
              <strong>{skillOutput.skillName}</strong>
              <span>{skillOutput.outputFileName}</span>
              <span>{skillOutput.outputExists ? "Done" : "Not made yet"}</span>
              <JobProgress job={jobs[skillOutput.skillName]} />
            </div>
          ))}
        </StepSection>

        <StepSection step={skillOutputsStep}>
          <SkillOutputs docName={docName} orientation={orientation} skillOutputs={docStatus.skillOutputs} />
        </StepSection>

        <StepSection step={imagesStep}>
          <button onClick={() => startStep("images")}>Generate images</button>
          <JobProgress job={jobs["images"]} doneCount={imagesDoneCount} totalCount={sceneCount} />
          <ImageGallery docName={docName} scenes={scenes} />
        </StepSection>

        <StepSection step={narrationStep}>
          <button onClick={() => startStep("narration")}>Generate narration</button>
          <JobProgress job={jobs["narration"]} doneCount={audioDoneCount} totalCount={sceneCount} />
          <NarrationPlayer docName={docName} scenes={scenes} />
        </StepSection>

        <StepSection step={threejsHtmlStep}>
          <p>Makes an animation for every scene with a Three.js prompt, one at a time and as long as its narration. Finished ones are skipped.</p>
          {threejsPromptScenes.length === 0 && <p>No scene in {narrativeFileName} has a Three.js prompt.</p>}
          <button onClick={() => startStep("threejs-html")}>Make Three.js animations</button>
          <JobProgress job={jobs["threejs-html"]} doneCount={threejsHtmlDoneCount} totalCount={threejsPromptScenes.length} />
        </StepSection>

        <StepSection step={animationTypesStep}>
          <AnimationTypePicker docName={docName} orientation={orientation} scenes={scenes} animationScenes={animationScenes} onSaved={refreshStatus} />
        </StepSection>

        <StepSection step={focalPointsStep}>
          <FocalPointPicker docName={docName} orientation={orientation} scenes={scenes} savedFocalCoords={focalCoords} onSaved={refreshStatus} />
        </StepSection>

        <StepSection step={threejsStep}>
          <button onClick={() => startStep("threejs")}>Make Three.js clips</button>
          <JobProgress job={jobs["threejs"]} doneCount={threejsScenes.filter((scene) => scene.clipFile).length} totalCount={threejsScenes.length} />
          <VideoGallery docName={docName} scenes={threejsScenes} />
        </StepSection>

        <StepSection step={parallaxStep}>
          <button onClick={() => startStep("parallax")}>Animate parallax scenes</button>
          <JobProgress job={jobs["parallax"]} doneCount={parallaxScenes.filter((scene) => scene.clipFile).length} totalCount={parallaxScenes.length} />
          <VideoGallery docName={docName} scenes={parallaxScenes} />
        </StepSection>

        <StepSection step={kreaStep}>
          <button onClick={() => startStep("krea")}>Animate Krea scenes</button>
          <JobProgress job={jobs["krea"]} doneCount={kreaScenes.filter((scene) => scene.clipFile).length} totalCount={kreaScenes.length} />
          <VideoGallery docName={docName} scenes={kreaScenes} />
        </StepSection>

        <StepSection step={finalVideoStep}>
          <button onClick={() => startStep("final-video")}>Make final video</button>
          <JobProgress job={jobs["final-video"]} />
          {/* The job status is added to the link so the player loads the new file once a re-render finishes */}
          {docStatus.finalVideoExists && <video className="final-video" src={getFileUrl("videos", docName, finalVideoFileName) + "?v=" + (jobs["final-video"] ? jobs["final-video"].status : "")} controls />}
        </StepSection>

        <StepSection step={descriptionStep}>
          <button onClick={() => startStep("description")}>Write description</button>
          <JobProgress job={jobs["description"]} />
          <SkillOutputs docName={docName} orientation={orientation} skillOutputs={[{ skillName: "/youtube-description-maker", outputFileName: descriptionFileName, outputExists: docStatus.descriptionExists }]} />
        </StepSection>
      </main>
    </div>
  );

  return (
    <div className="page">
      <div className="page-header">
        <h2>{docName}</h2>
        <nav className="page-tabs" aria-label="Page sections">
          <button aria-pressed={currentTab === "studio"} onClick={() => setCurrentTab("studio")}>Studio steps</button>
          <button aria-pressed={currentTab === "realPhotos"} onClick={() => setCurrentTab("realPhotos")}>Real photos</button>
        </nav>
      </div>
      {errorMessage}
      {currentTab === "studio" ? studioTab : <main className="real-photos-sheet">{realPhotosTab}</main>}
    </div>
  );
}
