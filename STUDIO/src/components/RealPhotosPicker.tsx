// The real photos page: goes through real_images_suggestions.md one scene at a time and shows its (up to) three suggestions
// - each suggestion has a clickable link and editable link, credit and caption fields
// - "Choose as real photo" keeps only that suggestion (with the edits) in the md and downloads it to images/<doc>/real_photos/scene_N.<ext>
//   so the other suggestions of the scene are deleted from the md
// - editing the fields of a suggestion before choosing it overwrites that suggestion with your own photo, credit and caption
// - "Remove all suggestions" removes the scene from the md (and any saved photo)
import { useEffect, useState } from "react";
import { getJson, postJson, getFileUrl, getDocApiUrl, addFileSuffix } from "../api";
import type { Scene, PhotoOption, RealImageSuggestions, Orientation } from "../types";

// Is the filename a real Commons file or a link (and not a "Suggestion (not found in search)" idea)?
function isUsablePhoto(filename: string): boolean {
  return filename.startsWith("File:") || filename.startsWith("http");
}

// Link that opens the photo's page on Commons (or the link itself), or a Commons search for suggestions that were not found
function getOptionLink(filename: string, searchTerms: string): string {
  if (filename.startsWith("http")) {
    return filename;
  }
  if (filename.startsWith("File:")) {
    return "https://commons.wikimedia.org/wiki/" + filename.replaceAll(" ", "_");
  }
  return "https://commons.wikimedia.org/w/index.php?search=" + encodeURIComponent(searchTerms || filename);
}

// Small preview picture: a 400px wide thumbnail for a Commons file name, or the link itself for a pasted image link
function getPreviewUrl(filename: string): string {
  if (filename.startsWith("http")) {
    return filename;
  }
  return "https://commons.wikimedia.org/wiki/Special:FilePath/" + encodeURIComponent(filename.replace("File:", "")) + "?width=400";
}

type PhotoOptionCardProps = {
  option: PhotoOption;
  onChoose: (chosenOption: PhotoOption) => void;
};

// One suggestion with editable link, credit and caption, and the button that chooses it
function PhotoOptionCard({ option, onChoose }: PhotoOptionCardProps) {
  const [filenameText, setFilenameText] = useState(option.filename);
  const [attributionText, setAttributionText] = useState(option.attribution);
  const [captionText, setCaptionText] = useState(option.caption);

  // The option with the edits, in the same keys the skill writes
  function getEditedOption(): PhotoOption {
    return { ...option, filename: filenameText, attribution: attributionText, caption: captionText };
  }

  return (
    <div className="real-photo-option">
      {isUsablePhoto(filenameText) ? <img src={getPreviewUrl(filenameText)} loading="lazy" /> : <div className="no-preview">search idea only</div>}
      <p>
        <a href={getOptionLink(filenameText, option["search terms"])} target="_blank">{isUsablePhoto(filenameText) ? filenameText : "Search Commons: " + (option["search terms"] || filenameText)}</a>
      </p>
      <p>License: {option.license}</p>

      <label>Link or file name</label>
      <input value={filenameText} onChange={(event) => setFilenameText(event.target.value)} />
      <label>Credit (html, e.g. &lt;a href="..."&gt;Author&lt;/a&gt;, CC BY-SA 2.0, via Wikimedia Commons)</label>
      <textarea rows={3} value={attributionText} onChange={(event) => setAttributionText(event.target.value)} />
      <label>Caption</label>
      <input value={captionText} onChange={(event) => setCaptionText(event.target.value)} />

      <button disabled={!isUsablePhoto(filenameText)} onClick={() => onChoose(getEditedOption())}>Choose as real photo</button>
    </div>
  );
}

type RealPhotosPickerProps = {
  docName: string;
  orientation: Orientation;
  scenes: Scene[];
};

export default function RealPhotosPicker({ docName, orientation, scenes }: RealPhotosPickerProps) {
  const suggestionsFileName = addFileSuffix("real_images_suggestions.md", orientation);
  // { headerText, sceneSections: [{ sceneNumber, options }] } from the server
  const [suggestions, setSuggestions] = useState<RealImageSuggestions | null>(null);
  const [loadErrorMessage, setLoadErrorMessage] = useState("");
  const [currentSectionIndex, setCurrentSectionIndex] = useState(0);
  const [busyMessage, setBusyMessage] = useState("");

  // Load the suggestions from the md
  function loadSuggestions() {
    getJson<RealImageSuggestions>(getDocApiUrl(orientation, docName) + "/real-photos")
      .then((loadedSuggestions) => {
        setSuggestions(loadedSuggestions);
        setLoadErrorMessage("");
      })
      .catch((error: Error) => setLoadErrorMessage("Could not read " + suggestionsFileName + ": " + error.message));
  }
  useEffect(loadSuggestions, [docName]);

  if (loadErrorMessage !== "") {
    return <p className="error-message">{loadErrorMessage}</p>;
  }
  if (suggestions === null) {
    return <p>Loading {suggestionsFileName}...</p>;
  }
  if (suggestions.sceneSections.length === 0) {
    return <p>No scenes left in {suggestionsFileName}.</p>;
  }

  const safeSectionIndex = Math.min(currentSectionIndex, suggestions.sceneSections.length - 1);
  const currentSection = suggestions.sceneSections[safeSectionIndex];
  const currentScene = scenes.find((scene) => scene.sceneNumber === currentSection.sceneNumber);

  // Choose one suggestion (with its edits) for the current scene, the other suggestions are deleted from the md
  function chooseOption(chosenOption: PhotoOption) {
    setBusyMessage("Downloading photo for scene " + currentSection.sceneNumber + "...");
    postJson(getDocApiUrl(orientation, docName) + "/real-photos/keep", { sceneNumber: currentSection.sceneNumber, chosenOption: chosenOption }).then(() => {
      setBusyMessage("Saved photo for scene " + currentSection.sceneNumber);
      loadSuggestions();
      setCurrentSectionIndex(Math.min(safeSectionIndex + 1, suggestions!.sceneSections.length - 1));
    });
  }

  // Remove the scene from the md, it doesn't need a real photo
  function removeScene() {
    postJson(getDocApiUrl(orientation, docName) + "/real-photos/delete", { sceneNumber: currentSection.sceneNumber }).then(() => {
      setBusyMessage("Scene " + currentSection.sceneNumber + " has no real photo now");
      loadSuggestions();
    });
  }

  return (
    <div>
      <div className="nav-row">
        <button className="secondary" disabled={safeSectionIndex === 0} onClick={() => setCurrentSectionIndex(safeSectionIndex - 1)}>Previous scene</button>
        <strong>Scene {currentSection.sceneNumber} ({safeSectionIndex + 1} / {suggestions.sceneSections.length})</strong>
        <button className="secondary" disabled={safeSectionIndex === suggestions.sceneSections.length - 1} onClick={() => setCurrentSectionIndex(safeSectionIndex + 1)}>Next scene</button>
        <button className="danger" onClick={removeScene}>Remove all suggestions for this scene</button>
        <span className="save-message">{busyMessage}</span>
      </div>

      <div className="real-photo-top">
        {currentScene && currentScene.imageFile && <img className="real-photo-scene-image" src={getFileUrl("images", docName, orientation, currentScene.imageFile)} />}
        <div>
          <p className="script-text">{currentScene ? currentScene.scriptText : ""}</p>
          {/* The photo already saved for this scene, if there is one */}
          {currentScene && currentScene.realPhotoFile && (
            <div>
              <p>Saved real photo:</p>
              <img className="saved-real-photo" src={getFileUrl("images", docName, orientation, "real_photos", currentScene.realPhotoFile)} />
            </div>
          )}
        </div>
      </div>

      {/* The key makes the cards start again from the md when the scene changes or suggestions get deleted */}
      <div className="real-photo-options">
        {currentSection.options.map((option, optionIndex) => (
          <PhotoOptionCard key={currentSection.sceneNumber + "-" + currentSection.options.length + "-" + optionIndex} option={option} onChoose={chooseOption} />
        ))}
      </div>
    </div>
  );
}
