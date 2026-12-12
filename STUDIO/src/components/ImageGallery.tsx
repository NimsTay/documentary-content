// Grid of every scene image made so far, inside a box that starts closed. Click an image to open it in the lightbox
import { useState } from "react";
import { getFileUrl } from "../api";
import type { Orientation, Scene, LightboxItem } from "../types";
import Lightbox from "./Lightbox";

type ImageGalleryProps = {
  docName: string;
  orientation: Orientation;
  scenes: Scene[];
};

export default function ImageGallery({ docName, orientation, scenes }: ImageGalleryProps) {
  // Index of the image open in the lightbox, or null when it is closed
  const [openIndex, setOpenIndex] = useState<number | null>(null);

  const scenesWithImages = scenes.filter((scene) => scene.imageFile);
  const lightboxItems: LightboxItem[] = scenesWithImages.map((scene) => ({ url: getFileUrl("images", docName, orientation, scene.imageFile!), label: "Scene " + scene.sceneNumber }));

  return (
    <details>
      <summary>Scene images ({scenesWithImages.length})</summary>
      <div className="thumbnail-grid">
        {scenesWithImages.map((scene, sceneIndex) => (
          <div key={scene.sceneNumber} className="thumbnail" onClick={() => setOpenIndex(sceneIndex)}>
            <img src={lightboxItems[sceneIndex].url} loading="lazy" />
            <span>Scene {scene.sceneNumber}</span>
          </div>
        ))}
      </div>
      {openIndex !== null && <Lightbox items={lightboxItems} openIndex={openIndex} setOpenIndex={setOpenIndex} mediaType="image" />}
    </details>
  );
}
