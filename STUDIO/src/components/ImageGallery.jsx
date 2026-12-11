// Grid of every scene image made so far, click one to open it in the lightbox
import { useState } from "react";
import { getFileUrl } from "../api.js";
import Lightbox from "./Lightbox.jsx";

export default function ImageGallery({ docName, scenes }) {
  // Index of the image open in the lightbox, or null when it is closed
  const [openIndex, setOpenIndex] = useState(null);

  const scenesWithImages = scenes.filter((scene) => scene.imageFile);
  const lightboxItems = scenesWithImages.map((scene) => ({ url: getFileUrl("images", docName, scene.imageFile), label: "Scene " + scene.sceneNumber }));

  return (
    <div>
      <div className="thumbnail-grid">
        {scenesWithImages.map((scene, sceneIndex) => (
          <div key={scene.sceneNumber} className="thumbnail" onClick={() => setOpenIndex(sceneIndex)}>
            <img src={lightboxItems[sceneIndex].url} loading="lazy" />
            <span>Scene {scene.sceneNumber}</span>
          </div>
        ))}
      </div>
      {openIndex !== null && <Lightbox items={lightboxItems} openIndex={openIndex} setOpenIndex={setOpenIndex} mediaType="image" />}
    </div>
  );
}
