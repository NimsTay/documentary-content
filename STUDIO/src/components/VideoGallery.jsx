// Grid of the finished clips (videos/<doc>/animated_narrated_clips/scene_N.mp4) for one animator, click one to play it in the lightbox
import { useState } from "react";
import { getFileUrl } from "../api.js";
import Lightbox from "./Lightbox.jsx";

export default function VideoGallery({ docName, scenes }) {
  // Index of the clip open in the lightbox, or null when it is closed
  const [openIndex, setOpenIndex] = useState(null);

  const scenesWithClips = scenes.filter((scene) => scene.clipFile);
  const lightboxItems = scenesWithClips.map((scene) => ({ url: getFileUrl("videos", docName, "animated_narrated_clips", scene.clipFile), label: "Scene " + scene.sceneNumber }));

  return (
    <div>
      <p>Scenes for this animator: {scenes.map((scene) => scene.sceneNumber).join(", ") || "none"}</p>
      <div className="thumbnail-grid">
        {scenesWithClips.map((scene, sceneIndex) => (
          <div key={scene.sceneNumber} className="thumbnail" onClick={() => setOpenIndex(sceneIndex)}>
            {/* The scene image is used as the clip's preview */}
            <img src={getFileUrl("images", docName, scene.imageFile || "")} loading="lazy" />
            <span>▶ Scene {scene.sceneNumber}</span>
          </div>
        ))}
      </div>
      {openIndex !== null && <Lightbox items={lightboxItems} openIndex={openIndex} setOpenIndex={setOpenIndex} mediaType="video" />}
    </div>
  );
}
