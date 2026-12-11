// Full screen viewer for images or videos, with previous / next buttons and arrow keys
// items is a list of { url, label }, mediaType is "image" or "video"
import { useEffect } from "react";
import type { LightboxItem } from "../types";

type LightboxProps = {
  items: LightboxItem[];
  openIndex: number;
  setOpenIndex: (newIndex: number | null) => void;
  mediaType: "image" | "video";
};

export default function Lightbox({ items, openIndex, setOpenIndex, mediaType }: LightboxProps) {
  // Arrow keys move between items, Escape closes
  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "ArrowRight") {
        setOpenIndex(Math.min(openIndex + 1, items.length - 1));
      }
      if (event.key === "ArrowLeft") {
        setOpenIndex(Math.max(openIndex - 1, 0));
      }
      if (event.key === "Escape") {
        setOpenIndex(null);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [openIndex, items.length]);

  const openItem = items[openIndex];

  return (
    <div className="lightbox" onClick={() => setOpenIndex(null)}>
      {/* Clicks inside the content don't close the lightbox */}
      <div className="lightbox-content" onClick={(event) => event.stopPropagation()}>
        {mediaType === "image" ? <img src={openItem.url} /> : <video key={openItem.url} src={openItem.url} controls autoPlay />}
        <div className="lightbox-controls">
          <button disabled={openIndex === 0} onClick={() => setOpenIndex(openIndex - 1)}>◀ Prev</button>
          <span>{openItem.label} ({openIndex + 1} / {items.length})</span>
          <button disabled={openIndex === items.length - 1} onClick={() => setOpenIndex(openIndex + 1)}>Next ▶</button>
          <button onClick={() => setOpenIndex(null)}>Close</button>
        </div>
      </div>
    </div>
  );
}
