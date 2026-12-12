// Plays the narration clip of one scene at a time (audio/<doc>/scene_N.mp3) with its script, and moves to the next or previous scene
import { useState } from "react";
import { getFileUrl } from "../api";
import type { Orientation, Scene } from "../types";

type NarrationPlayerProps = {
  docName: string;
  orientation: Orientation;
  scenes: Scene[];
};

export default function NarrationPlayer({ docName, orientation, scenes }: NarrationPlayerProps) {
  // Only scenes whose audio has been made can be played
  const scenesWithAudio = scenes.filter((scene) => scene.audioFile);
  const [currentSceneIndex, setCurrentSceneIndex] = useState(0);
  // When on, the next scene starts playing as soon as the current one ends
  const [playNextAutomatically, setPlayNextAutomatically] = useState(true);

  if (scenesWithAudio.length === 0) {
    return <p>No narration clips yet.</p>;
  }

  // Stay inside the list if fewer clips exist than the index (e.g. while audio is still being made)
  const safeSceneIndex = Math.min(currentSceneIndex, scenesWithAudio.length - 1);
  const currentScene = scenesWithAudio[safeSceneIndex];

  // Move to the next scene when the clip ends, if auto play is on
  function handleAudioEnded() {
    if (playNextAutomatically && safeSceneIndex < scenesWithAudio.length - 1) {
      setCurrentSceneIndex(safeSceneIndex + 1);
    }
  }

  return (
    <div className="narration-player">
      <h3>Scene {currentScene.sceneNumber} ({safeSceneIndex + 1} / {scenesWithAudio.length})</h3>
      {currentScene.imageFile && <img className="narration-image" src={getFileUrl("images", docName, orientation, currentScene.imageFile)} />}
      <p className="script-text">{currentScene.scriptText}</p>
      {/* key makes the player load the new clip when the scene changes */}
      <audio key={currentScene.audioFile} src={getFileUrl("audio", docName, orientation, currentScene.audioFile!)} controls autoPlay={safeSceneIndex > 0} onEnded={handleAudioEnded} />
      <div className="nav-row">
        <button className="secondary" disabled={safeSceneIndex === 0} onClick={() => setCurrentSceneIndex(safeSceneIndex - 1)}>Previous scene</button>
        <button className="secondary" disabled={safeSceneIndex === scenesWithAudio.length - 1} onClick={() => setCurrentSceneIndex(safeSceneIndex + 1)}>Next scene</button>
        <label>
          <input type="checkbox" checked={playNextAutomatically} onChange={(event) => setPlayNextAutomatically(event.target.checked)} /> play next automatically
        </label>
      </div>
    </div>
  );
}
