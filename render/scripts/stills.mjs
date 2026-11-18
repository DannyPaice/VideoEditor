// Render several stills of one composition with a single bundle (much faster than repeated
// `remotion still`). Used by pipeline/graphics_agent.py so the agent can look at its graphic.
// Usage: node scripts/stills.mjs <composition> <props.json> <outDir> <frame,frame,...> [scale]
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition } from "@remotion/renderer";
import fs from "node:fs";
import path from "node:path";

const [composition, propsFile, outDir, framesArg, scale = "0.5"] = process.argv.slice(2);
const inputProps = JSON.parse(fs.readFileSync(propsFile, "utf8"));
const serveUrl = await bundle({ entryPoint: path.resolve("src/index.ts") });
const comp = await selectComposition({ serveUrl, id: composition, inputProps });
fs.mkdirSync(outDir, { recursive: true });
for (const f of framesArg.split(",").map(Number)) {
  const frame = Math.max(0, Math.min(comp.durationInFrames - 1, f));
  const output = path.join(outDir, `frame-${frame}.png`);
  await renderStill({ composition: comp, serveUrl, inputProps, frame, output, scale: Number(scale) });
  console.log(output);
}
