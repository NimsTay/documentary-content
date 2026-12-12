// One tab per skill output file (real image suggestions, thumbnail prompt, titles, model suggestions), rendered as markdown
import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { getJson, getDocApiUrl } from "../api";
import type { SkillOutput, Orientation } from "../types";

type SkillOutputsProps = {
  docName: string;
  orientation: Orientation;
  skillOutputs: SkillOutput[];
};

export default function SkillOutputs({ docName, orientation, skillOutputs }: SkillOutputsProps) {
  // The file whose tab is open, and its text
  const [openFileName, setOpenFileName] = useState(skillOutputs[0].outputFileName);
  const [openFileText, setOpenFileText] = useState("");

  // Is the open file there yet? Used to load it again once the skill writes it
  const openFileExists = skillOutputs.find((skillOutput) => skillOutput.outputFileName === openFileName)!.outputExists;

  // Load the open file's text when the tab changes or the file appears
  useEffect(() => {
    getJson<{ text: string }>(getDocApiUrl(orientation, docName) + "/text/" + openFileName).then((response) => setOpenFileText(response.text));
  }, [docName, openFileName, openFileExists]);

  // json and txt files are shown as a code block so they keep their layout
  let markdownText = openFileText;
  if (openFileName.endsWith(".json")) {
    markdownText = "```json\n" + openFileText + "\n```";
  }
  if (openFileName.endsWith(".txt")) {
    markdownText = "```\n" + openFileText + "\n```";
  }

  return (
    <div>
      <div className="tabs">
        {skillOutputs.map((skillOutput) => (
          <button key={skillOutput.outputFileName} className={skillOutput.outputFileName === openFileName ? "tab active" : "tab"} onClick={() => setOpenFileName(skillOutput.outputFileName)}>
            {skillOutput.outputFileName} {skillOutput.outputExists ? "" : "(not made yet)"}
          </button>
        ))}
      </div>
      {/* Open at first, click "output" to collapse it like the logs */}
      <details open>
        <summary>output</summary>
        <div className="markdown-box">
          {openFileExists ? <ReactMarkdown remarkPlugins={[remarkGfm]}>{markdownText}</ReactMarkdown> : <p>Not made yet.</p>}
        </div>
      </details>
    </div>
  );
}
