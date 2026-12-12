// Web version of image_coords_extractor.py: click the focal point on every scene image, then "Save & Next"
// Saves inputs/<doc>/focal_coords.json in the same format: { "scene_1": { "x": 1121, "y": 1109 } } (x and y in full size image pixels)
import { useState } from "react";
import type { MouseEvent } from "react";
import { getFileUrl, postJson, getDocApiUrl } from "../api";
import type { Scene, FocalPoint, FocalCoords, Orientation } from "../types";

type FocalPointPickerProps = {
  docName: string;
  orientation: Orientation;
  scenes: Scene[];
  savedFocalCoords: FocalCoords;
  onSaved: () => void;
};

export default function FocalPointPicker({ docName, orientation, scenes, savedFocalCoords, onSaved }: FocalPointPickerProps) {
  // Only scenes with an image can get a focal point
  const scenesWithImages = scenes.filter((scene) => scene.imageFile);

  // Every focal point so far, starting from what is already saved
  const [focalCoords, setFocalCoords] = useState(savedFocalCoords);
  // Start on the first scene that has no focal point yet
  const firstMissingIndex = scenesWithImages.findIndex((scene) => !savedFocalCoords["scene_" + scene.sceneNumber]);
  const [currentSceneIndex, setCurrentSceneIndex] = useState(firstMissingIndex === -1 ? 0 : firstMissingIndex);
  // The point clicked on the current image, in full size pixels: { x, y }
  const [clickedPoint, setClickedPoint] = useState<FocalPoint | null>(null);
  // Full size of the current image, read when it loads, used to place the red marker
  const [imageNaturalSize, setImageNaturalSize] = useState<{ width: number; height: number } | null>(null);

  const currentScene = scenesWithImages[currentSceneIndex];
  const currentSceneKey = "scene_" + currentScene.sceneNumber;
  // Show the new click, or the saved point if there is no new click
  const shownPoint: FocalPoint | undefined = clickedPoint || focalCoords[currentSceneKey];

  // Turn the click on the shrunk image into full size image pixels (same as dividing by the scale in the tkinter script)
  function handleImageClick(event: MouseEvent<HTMLImageElement>) {
    const imageElement = event.currentTarget;
    const imageBox = imageElement.getBoundingClientRect();
    const shrinkScale = imageBox.width / imageElement.naturalWidth;
    const fullSizeX = Math.round((event.clientX - imageBox.left) / shrinkScale);
    const fullSizeY = Math.round((event.clientY - imageBox.top) / shrinkScale);
    setClickedPoint({ x: fullSizeX, y: fullSizeY });
  }

  // Save every focal point (same as the tkinter script, which rewrites the whole file each time) and go to the next image
  function saveAndNext() {
    const updatedFocalCoords = { ...focalCoords, [currentSceneKey]: shownPoint! };
    setFocalCoords(updatedFocalCoords);
    postJson(getDocApiUrl(orientation, docName) + "/focal-coords", updatedFocalCoords).then(onSaved);
    setClickedPoint(null);
    if (currentSceneIndex < scenesWithImages.length - 1) {
      setCurrentSceneIndex(currentSceneIndex + 1);
    }
  }

  // Move to another scene without saving
  function goToScene(sceneIndex: number) {
    setClickedPoint(null);
    setCurrentSceneIndex(sceneIndex);
  }

  const savedCount = scenesWithImages.filter((scene) => focalCoords["scene_" + scene.sceneNumber]).length;

  return (
    <div>
      <p>{savedCount} / {scenesWithImages.length} focal points saved. Click the image where the zoom should end.</p>
      <div className="focal-image-box">
        <img src={getFileUrl("images", docName, orientation, currentScene.imageFile!)} onClick={handleImageClick} onLoad={(event) => setImageNaturalSize({ width: event.currentTarget.naturalWidth, height: event.currentTarget.naturalHeight })} />
        {/* Red marker at the clicked or saved point */}
        {shownPoint && imageNaturalSize && <FocalMarker point={shownPoint} imageNaturalSize={imageNaturalSize} />}
      </div>
      <div className="nav-row">
        <button className="secondary" disabled={currentSceneIndex === 0} onClick={() => goToScene(currentSceneIndex - 1)}>Previous</button>
        <span>
          Scene {currentScene.sceneNumber} ({currentSceneIndex + 1} / {scenesWithImages.length}) {shownPoint ? "x=" + shownPoint.x + ", y=" + shownPoint.y : "no point yet"}
        </span>
        <button disabled={!shownPoint} onClick={saveAndNext}>Save and next</button>
        <button className="secondary" disabled={currentSceneIndex === scenesWithImages.length - 1} onClick={() => goToScene(currentSceneIndex + 1)}>Skip</button>
      </div>
    </div>
  );
}

type FocalMarkerProps = {
  point: FocalPoint;
  imageNaturalSize: { width: number; height: number };
};

// The red dot on the image, placed as a percent of the full size image so it stays in the right spot however big the image is shown
function FocalMarker({ point, imageNaturalSize }: FocalMarkerProps) {
  return <div className="focal-marker" style={{ left: (point.x / imageNaturalSize.width) * 100 + "%", top: (point.y / imageNaturalSize.height) * 100 + "%" }} />;
}
