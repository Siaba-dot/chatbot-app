// Fono keitimo (MediaPipe) WebAssembly failai patiekiami iš mūsų pačių serverio – ne iš svetimo CDN.
// Paleidžiama automatiškai prieš „npm run build“ ir „npm run dev“.
import { cpSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const web = join(dirname(fileURLToPath(import.meta.url)), "..");
const dst = join(web, "public", "mediapipe", "wasm");
mkdirSync(dst, { recursive: true });
cpSync(join(web, "node_modules", "@mediapipe", "tasks-vision", "wasm"), dst, { recursive: true });
console.log("MediaPipe wasm →", dst);
