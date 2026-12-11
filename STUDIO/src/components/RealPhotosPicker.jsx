// Goes through real_images_suggestions.md one scene at a time and shows its (up to) three Commons suggestions
// - "Keep this one" keeps only that suggestion in the md and downloads it to images/<doc>/real_photos/scene_N.<ext>
// - "Use my own photo" does the same with a link, attribution and caption you paste in
// - "No real photo for this scene" removes the scene from the md (and any saved photo)
import { useEffect, useState } from "react";
import { getJson, postJson, getFileUrl } from "../api.js";

// Preview link for a Commons file name, e.g. "File:Edison.jpg" -> a 400px wide thumbnail
function getCommonsPreviewUrl(filename) {
  return "https://commons.wikimedia.org/wiki/Special:FilePath/" + encodeURIComponent(filename.replace("File:", "")) + "?width=400";
}

export default function RealPhotosPicker({ docName, scenes }) {
  // { headerText, sceneSections: [{ sceneNumber, options }] } from the server
  const [suggestions, setSuggestions] = useState(null);
  const [currentSectionIndex, setCurrentSectionIndex] = useState(0);
  // The "use my own photo" form
  const [ownPhotoLink, setOwnPhotoLink] = useState("");
  const [ownPhotoAttribution, setOwnPhotoAttribution] = useState("");
  const [ownPhotoCaption, setOwnPhotoCaption] = useState("");
  const [busyMessage, setBusyMessage] = useState("");

  // Load the suggestions from the md
  function loadSuggestions() {
    getJson("/api/docs/" + docName + "/real-photos").then(setSuggestions);
  }
  useEffect(loadSuggestions, [docName]);

  if (suggestions === null) {
    return <p>Loading real_images_suggestions.md...</p>;
  }
  if (suggestions.sceneSections.length === 0) {
    return <p>No scenes left in real_images_suggestions.md.</p>;
  }

  const safeSectionIndex = Math.min(currentSectionIndex, suggestions.sceneSections.length - 1);
  const currentSection = suggestions.sceneSections[safeSectionIndex];
  const currentScene = scenes.find((scene) => scene.sceneNumber === currentSection.sceneNumber);

  // Empty the own photo form and go to the next scene
  function goToNextScene() {
    setOwnPhotoLink("");
    setOwnPhotoAttribution("");
    setOwnPhotoCaption("");
    setCurrentSectionIndex(Math.min(safeSectionIndex + 1, suggestions.sceneSections.length - 1));
  }

  // Keep one suggestion (or your own photo) for the current scene
  function keepPhoto(chosenOption) {
    setBusyMessage("Downloading photo for scene " + currentSection.sceneNumber + "...");
    postJson("/api/docs/" + docName + "/real-photos/keep", { sceneNumber: currentSection.sceneNumber, chosenOption: chosenOption }).then(() => {
      setBusyMessage("Saved photo for scene " + currentSection.sceneNumber);
      loadSuggestions();
      goToNextScene();
    });
  }

  // Keep the photo from the "use my own photo" form, with the same keys the skill writes
  function keepOwnPhoto() {
    keepPhoto({
      script: currentSection.options[0] ? currentSection.options[0].script : "",
      filename: ownPhotoLink,
      "search terms": "",
      license: "",
      attribution: ownPhotoAttribution,
      caption: ownPhotoCaption,
    });
  }

  // Remove the scene from the md, it doesn't need a real photo
  function removeScene() {
    postJson("/api/docs/" + docName + "/real-photos/delete", { sceneNumber: currentSection.sceneNumber }).then(() => {
      setBusyMessage("Scene " + currentSection.sceneNumber + " has no real photo now");
      loadSuggestions();
    });
  }

  return (
    <div>
      <div className="nav-row">
        <button disabled={safeSectionIndex === 0} onClick={() => setCurrentSectionIndex(safeSectionIndex - 1)}>◀ Prev scene</button>
        <strong>Scene {currentSection.sceneNumber} ({safeSectionIndex + 1} / {suggestions.sceneSections.length})</strong>
        <button disabled={safeSectionIndex === suggestions.sceneSections.length - 1} onClick={() => setCurrentSectionIndex(safeSectionIndex + 1)}>Next scene ▶</button>
        <button className="danger" onClick={removeScene}>🗑 No real photo for this scene</button>
        <span className="save-message">{busyMessage}</span>
      </div>

      <div className="real-photo-top">
        {currentScene && currentScene.imageFile && <img className="real-photo-scene-image" src={getFileUrl("images", docName, currentScene.imageFile)} />}
        <div>
          <p className="script-text">{currentScene ? currentScene.scriptText : ""}</p>
          {/* The photo already saved for this scene, if there is one */}
          {currentScene && currentScene.realPhotoFile && (
            <div>
              <p>Saved real photo:</p>
              <img className="saved-real-photo" src={getFileUrl("images", docName, "real_photos", currentScene.realPhotoFile)} />
            </div>
          )}
        </div>
      </div>

      <div className="real-photo-options">
        {currentSection.options.map((option, optionIndex) => (
          <div key={optionIndex} className="real-photo-option">
            {option.filename ? <img src={getCommonsPreviewUrl(option.filename)} loading="lazy" /> : <div className="no-preview">search idea only</div>}
            <p><strong>{option.filename || option["search terms"]}</strong></p>
            <p>Caption: {option.caption}</p>
            <p>License: {option.license}</p>
            {/* The attribution is the Commons anchor tag the skill wrote, shown as a clickable link */}
            <p dangerouslySetInnerHTML={{ __html: option.attribution }} />
            {option.filename ? (
              <button onClick={() => keepPhoto(option)}>✔ Keep this one</button>
            ) : (
              <a href={"https://commons.wikimedia.org/w/index.php?search=" + encodeURIComponent(option["search terms"] || "")} target="_blank">Search Commons</a>
            )}
          </div>
        ))}
      </div>

      <div className="own-photo-form">
        <h4>Use my own photo</h4>
        <input placeholder="Image link (a direct image URL or a commons.wikimedia.org/wiki/File:... page)" value={ownPhotoLink} onChange={(event) => setOwnPhotoLink(event.target.value)} />
        <input placeholder='Attribution, e.g. <a href="...">Author</a>, CC BY-SA 2.0, via Wikimedia Commons' value={ownPhotoAttribution} onChange={(event) => setOwnPhotoAttribution(event.target.value)} />
        <input placeholder="Caption shown under the photo in the video" value={ownPhotoCaption} onChange={(event) => setOwnPhotoCaption(event.target.value)} />
        <button disabled={ownPhotoLink === ""} onClick={keepOwnPhoto}>✔ Keep my photo</button>
      </div>
    </div>
  );
}
