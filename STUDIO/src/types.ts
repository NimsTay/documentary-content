// Shared types for the data the server (server.js) sends to the page

// The shape of the video: horizontal is 16:9, vertical is 9:16 for phones (its files end with "-mobile")
export type Orientation = "horizontal" | "vertical";

// One step of the pipeline as shown on the page. toolName is the skill, script or file behind it
export type Step = {
  stepNumber: number;
  title: string;
  toolName: string;
  isDone: boolean;
  hasFailed: boolean;
  isLocked: boolean;
  lockedReason?: string;
};

// One running or finished step of the pipeline, with its printed log
export type Job = {
  status: "running" | "done" | "failed";
  logLines: string[];
};

// One scene of narrative.md with the name of each file made for it (null when not made yet)
export type Scene = {
  sceneNumber: number;
  scriptText: string;
  threejsPrompt: string;
  imageFile: string | null;
  hasThreejsPrompt: boolean;
  audioFile: string | null;
  clipFile: string | null;
  realPhotoFile: string | null;
  htmlFile: string | null;
};

// One of the skills that make a file in the doc folder
export type SkillOutput = {
  skillName: string;
  outputFileName: string;
  outputExists: boolean;
};

// The three animators and the key each one uses in animation_scenes_type.json
export type AnimatorKey = "parallax" | "video" | "threejs";

// animation_scenes_type.json, the scene entries can be 7 or "scene_7"
export type AnimationScenes = {
  parallax: (number | string)[];
  video: (number | string)[];
  threejs?: (number | string)[];
};

// A point on a scene image in full size pixels
export type FocalPoint = {
  x: number;
  y: number;
};

// focal_coords.json: { "scene_1": { x, y } }
export type FocalCoords = Record<string, FocalPoint>;

// Everything the server knows about one doc (see /api/:orientation/docs/:docName/status in server.js)
export type DocStatus = {
  docFolderExists: boolean;
  narrativeExists: boolean;
  skillOutputs: SkillOutput[];
  scenes: Scene[];
  animationScenes: AnimationScenes | null;
  focalCoords: FocalCoords | null;
  finalVideoExists: boolean;
  descriptionExists: boolean;
  jobs: Record<string, Job>;
};

// One real photo suggestion of real_images_suggestions.md
export type PhotoOption = {
  script: string;
  filename: string;
  "search terms": string;
  license: string;
  attribution: string;
  caption: string;
};

// The suggestions of one scene
export type SceneSection = {
  sceneNumber: number;
  options: PhotoOption[];
};

// real_images_suggestions.md split into its header and one section per scene
export type RealImageSuggestions = {
  headerText: string;
  sceneSections: SceneSection[];
};

// One image or video shown in the lightbox
export type LightboxItem = {
  url: string;
  label: string;
};
