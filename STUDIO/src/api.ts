// Small helpers to talk to the bridge server (server.js)
import type { Orientation } from "./types";

// GET a json response from the server, ResponseType is the shape of the json
export async function getJson<ResponseType>(url: string): Promise<ResponseType> {
  const response = await fetch(url);
  return response.json();
}

// POST a json body to the server and return its json response
export async function postJson(url: string, body?: object) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  return response.json();
}

// Start of every server address for one doc, e.g. getDocApiUrl("vertical", "elec") -> "/api/vertical/docs/elec"
export function getDocApiUrl(orientation: Orientation, docName: string): string {
  return "/api/" + orientation + "/docs/" + docName;
}

// Vertical files end with "-mobile", e.g. "narrative.md" -> "narrative-mobile.md" (same as addFileSuffix in server.js)
export function addFileSuffix(fileName: string, orientation: Orientation): string {
  if (orientation === "vertical") {
    return fileName.replace(/(\.[^.]+)$/, "-mobile$1");
  }
  return fileName;
}

// Link to a file inside documentary-content, e.g. getFileUrl("images", "elec", "horizontal", "scene_1.png")
export function getFileUrl(...pathParts: string[]): string {
  return "/files/" + pathParts.map((pathPart) => encodeURIComponent(pathPart)).join("/");
}
