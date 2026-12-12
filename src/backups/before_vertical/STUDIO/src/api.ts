// Small helpers to talk to the bridge server (server.js)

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

// Link to a file inside documentary-content, e.g. getFileUrl("images", "elec", "scene_1.png")
export function getFileUrl(...pathParts: string[]): string {
  return "/files/" + pathParts.map((pathPart) => encodeURIComponent(pathPart)).join("/");
}
