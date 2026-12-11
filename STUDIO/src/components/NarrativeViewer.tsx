// Shows narrative.md rendered as markdown, inside a box that starts closed and opens when "narrative.md" is clicked
import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { getJson } from "../api";

type NarrativeViewerProps = {
  docName: string;
};

export default function NarrativeViewer({ docName }: NarrativeViewerProps) {
  // The text of narrative.md
  const [narrativeText, setNarrativeText] = useState("");

  // Load narrative.md when the component appears
  useEffect(() => {
    getJson<{ text: string }>("/api/docs/" + docName + "/text/narrative.md").then((response) => setNarrativeText(response.text));
  }, [docName]);

  return (
    <details>
      <summary>narrative.md</summary>
      <div className="markdown-box">
        <ReactMarkdown remarkPlugins={[remarkGfm]}>{narrativeText}</ReactMarkdown>
      </div>
    </details>
  );
}
