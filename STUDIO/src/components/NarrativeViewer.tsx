// Shows narrative.md (or narrative-mobile.md) rendered as markdown, inside a box that starts closed and opens when "narrative.md" is clicked
import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { getJson, getDocApiUrl, addFileSuffix } from "../api";
import type { Orientation } from "../types";

type NarrativeViewerProps = {
  docName: string;
  orientation: Orientation;
};

export default function NarrativeViewer({ docName, orientation }: NarrativeViewerProps) {
  const narrativeFileName = addFileSuffix("narrative.md", orientation);
  // The text of narrative.md
  const [narrativeText, setNarrativeText] = useState("");

  // Load narrative.md when the component appears
  useEffect(() => {
    getJson<{ text: string }>(getDocApiUrl(orientation, docName) + "/text/" + narrativeFileName).then((response) => setNarrativeText(response.text));
  }, [docName, narrativeFileName]);

  return (
    <details>
      <summary>{narrativeFileName}</summary>
      <div className="markdown-box">
        <ReactMarkdown remarkPlugins={[remarkGfm]}>{narrativeText}</ReactMarkdown>
      </div>
    </details>
  );
}
