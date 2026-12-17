// Shell of video-studio: the name, the doc name box and the switch between the Horizontal page and the Vertical page
// Each page (OrientationPage) has its own studio steps and real photos, for the 16:9 video or the 9:16 mobile video
import { useState } from "react";
import type { FormEvent } from "react";
import type { Orientation } from "./types";
import OrientationPage from "./components/OrientationPage";

// The two pages, with the shape and length of the video each one makes
const orientationChoices: { orientation: Orientation; label: string; description: string }[] = [
  { orientation: "horizontal", label: "Horizontal", description: "16:9, about 10 min" },
  { orientation: "vertical", label: "Vertical", description: "9:16, about 3 min" },
];

export default function App() {
  // What is typed in the doc name box, and the doc name once "Open" is clicked
  const [docNameInput, setDocNameInput] = useState("");
  const [docName, setDocName] = useState("");
  // Which page is shown
  const [orientation, setOrientation] = useState<Orientation>("horizontal");
  // Whether the dark theme is on, remembered between visits
  const [isDarkMode, setIsDarkMode] = useState(() => localStorage.getItem("theme") === "dark");

  // Open the typed doc (runs for the button and for the Enter key)
  function openDoc(event: FormEvent) {
    event.preventDefault();
    setDocName(docNameInput);
  }

  // Switch between the light and dark theme and save the choice
  function toggleDarkMode() {
    const nextIsDarkMode = !isDarkMode;
    setIsDarkMode(nextIsDarkMode);
    localStorage.setItem("theme", nextIsDarkMode ? "dark" : "light");
  }

  return (
    // The orientation class sets the page color and the shape of every scene picture, the dark class swaps the colors (see App.css)
    <div className={"app " + orientation + (isDarkMode ? " dark" : "")}>
      <header className="masthead">
        <h1>Video Studio</h1>

        <form className="doc-form" onSubmit={openDoc}>
          <label htmlFor="doc-name">Doc name</label>
          <input id="doc-name" placeholder="elec" value={docNameInput} onChange={(event) => setDocNameInput(event.target.value.trim())} />
          <button type="submit" disabled={docNameInput === ""}>Open</button>
        </form>

        <nav className="orientation-switch" aria-label="Video shape">
          {orientationChoices.map((choice) => (
            <button key={choice.orientation} className="orientation-button" aria-pressed={choice.orientation === orientation} onClick={() => setOrientation(choice.orientation)}>
              {/* A small frame in the shape of the video */}
              <span className={"frame-icon " + choice.orientation} />
              <span>
                <strong>{choice.label}</strong>
                <small>{choice.description}</small>
              </span>
            </button>
          ))}
        </nav>

        {/* Switches the whole app between the light and dark colors */}
        <button type="button" className="theme-toggle" aria-pressed={isDarkMode} onClick={toggleDarkMode}>
          {isDarkMode ? "Light mode" : "Dark mode"}
        </button>
      </header>

      {docName === "" ? (
        <p className="empty-message">Type a doc name and open it to start. A new name starts a new documentary.</p>
      ) : (
        // The key starts a fresh page when the doc or the orientation changes
        <OrientationPage key={orientation + "/" + docName} docName={docName} orientation={orientation} />
      )}
    </div>
  );
}
