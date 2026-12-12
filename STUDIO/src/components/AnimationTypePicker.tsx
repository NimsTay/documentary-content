// Goes through the scenes one by one, showing the scene image next to its Three.js animation, so you can pick its animator: parallax, video (Krea) or threejs
// The picks are saved to inputs/<doc>/animation_scenes_type.json, which the later steps need
import { useState } from "react";
import { getFileUrl, postJson, getDocApiUrl, addFileSuffix } from "../api";
import type { Scene, AnimationScenes, AnimatorKey, Orientation } from "../types";

// The three animators and the key each one uses in animation_scenes_type.json
const animatorChoices: { animatorKey: AnimatorKey; label: string }[] = [
  { animatorKey: "parallax", label: "Parallax" },
  { animatorKey: "video", label: "Video (Krea)" },
  { animatorKey: "threejs", label: "Three.js" },
];

// Turns a saved animation_scenes_type.json into { sceneNumber: animatorKey }
function getSavedPicks(animationScenes: AnimationScenes | null): Record<number, AnimatorKey> {
  const savedPicks: Record<number, AnimatorKey> = {};
  if (!animationScenes) {
    return savedPicks;
  }
  for (const animatorChoice of animatorChoices) {
    for (const sceneEntry of animationScenes[animatorChoice.animatorKey] || []) {
      savedPicks[parseInt(String(sceneEntry).replace("scene_", ""))] = animatorChoice.animatorKey;
    }
  }
  return savedPicks;
}

type AnimationTypePickerProps = {
  docName: string;
  orientation: Orientation;
  scenes: Scene[];
  animationScenes: AnimationScenes | null;
  onSaved: () => void;
};

export default function AnimationTypePicker({ docName, orientation, scenes, animationScenes, onSaved }: AnimationTypePickerProps) {
  // { sceneNumber: animatorKey } for every scene picked so far, starting from what is already saved
  const [picksBySceneNumber, setPicksBySceneNumber] = useState(getSavedPicks(animationScenes));
  // The scene shown in the big viewer
  const [currentSceneIndex, setCurrentSceneIndex] = useState(0);
  const [saveMessage, setSaveMessage] = useState("");

  const animationTypesFileName = addFileSuffix("animation_scenes_type.json", orientation);
  const currentScene = scenes[currentSceneIndex];
  const pickedCount = scenes.filter((scene) => picksBySceneNumber[scene.sceneNumber]).length;
  const allScenesPicked = pickedCount === scenes.length;

  // Pick the animator for the current scene, then move on to the next scene
  function pickAnimator(animatorKey: AnimatorKey) {
    setPicksBySceneNumber({ ...picksBySceneNumber, [currentScene.sceneNumber]: animatorKey });
    setSaveMessage("");
    if (currentSceneIndex < scenes.length - 1) {
      setCurrentSceneIndex(currentSceneIndex + 1);
    }
  }

  // Save the picks as lists of scene numbers per animator, e.g. { parallax: [2, 5], video: [1], threejs: [3] }
  function savePicks() {
    const scenesByAnimator: Record<AnimatorKey, number[]> = { parallax: [], video: [], threejs: [] };
    for (const scene of scenes) {
      scenesByAnimator[picksBySceneNumber[scene.sceneNumber]].push(scene.sceneNumber);
    }
    postJson(getDocApiUrl(orientation, docName) + "/animation-scenes", scenesByAnimator).then(() => {
      setSaveMessage("Saved " + animationTypesFileName);
      onSaved();
    });
  }

  return (
    <div>
      <div className="viewer">
        <div className="viewer-pictures">
          <figure>
            <img src={getFileUrl("images", docName, currentScene.imageFile || "")} />
            <figcaption>Scene image</figcaption>
          </figure>
          <figure>
            {currentScene.threejsFile ? <iframe key={currentScene.threejsFile} title="Three.js animation" sandbox="allow-scripts" src={getFileUrl("threejs_animations", docName, currentScene.threejsFile)} /> : <div className="no-animation">Not made for this scene</div>}
            <figcaption>Three.js animation</figcaption>
          </figure>
        </div>
        <div className="viewer-side">
          <h3>Scene {currentScene.sceneNumber} ({currentSceneIndex + 1} / {scenes.length})</h3>
          <p className="script-text">{currentScene.scriptText}</p>
          {animatorChoices.map((animatorChoice) => (
            <button key={animatorChoice.animatorKey} disabled={animatorChoice.animatorKey === "threejs" && !currentScene.threejsFile} className={picksBySceneNumber[currentScene.sceneNumber] === animatorChoice.animatorKey ? "choice picked" : "choice"} onClick={() => pickAnimator(animatorChoice.animatorKey)}>
              {animatorChoice.label}
            </button>
          ))}
          <div className="nav-row">
            <button className="secondary" disabled={currentSceneIndex === 0} onClick={() => setCurrentSceneIndex(currentSceneIndex - 1)}>Previous</button>
            <button className="secondary" disabled={currentSceneIndex === scenes.length - 1} onClick={() => setCurrentSceneIndex(currentSceneIndex + 1)}>Next</button>
          </div>
        </div>
      </div>

      {/* Small strip of every scene with its pick, click one to jump to it */}
      <div className="pick-strip">
        {scenes.map((scene, sceneIndex) => (
          <div key={scene.sceneNumber} className={sceneIndex === currentSceneIndex ? "pick-chip current" : "pick-chip"} onClick={() => setCurrentSceneIndex(sceneIndex)}>
            {scene.sceneNumber}: {picksBySceneNumber[scene.sceneNumber] || "none"}
          </div>
        ))}
      </div>

      <p>{pickedCount} / {scenes.length} scenes picked</p>
      <button disabled={!allScenesPicked} onClick={savePicks}>Save {animationTypesFileName}</button>
      <span className="save-message">{saveMessage}</span>
    </div>
  );
}
