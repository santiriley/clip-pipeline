import { Episode, Scene, Word } from "./types";
import { FPS } from "./theme";

const WPS = 2.8; // narration speed estimate when there is no audio yet
const PAD = 0.35; // breath between scenes, seconds

type Pace = { scriptVariant?: string; format?: string; scenes?: { kind: string }[] };

/** Story-shape and the roundup use a short join. A deal keeps the original 0.35s breath between scenes. */
export const scenePad = (ep?: Pace): number => {
  if (ep?.scriptVariant === "story-shape" || ep?.format === "roundup" || ep?.scenes?.some((s) => s.kind === "intro")) return 0.12;
  return PAD;
};

export const sceneSeconds = (s: Scene, ep?: Pace): number => {
  const pad = scenePad(ep);
  if (s.durationSec && s.durationSec > 0) return s.durationSec + pad;
  const words = s.narration.trim().split(/\s+/).filter(Boolean).length;
  const min = ep?.scriptVariant === "story-shape" ? 1.6 : 2.5;
  return Math.max(min, words / WPS) + pad;
};

export type Timed = { scene: Scene; from: number; frames: number; index: number };

export const layout = (ep: Episode): { timed: Timed[]; total: number } => {
  let from = 0;
  const timed = ep.scenes.map((scene, index) => {
    const frames = Math.round(sceneSeconds(scene, ep) * FPS);
    const t = { scene, from, frames, index };
    from += frames;
    return t;
  });
  return { timed, total: from + Math.round(0.8 * FPS) };
};

/** Word timings for a scene: real ones from TTS, or spread evenly over the estimated duration. */
export const sceneWords = (s: Scene): Word[] => {
  if (s.words && s.words.length) return s.words;
  const toks = s.narration.trim().split(/\s+/).filter(Boolean);
  const dur = sceneSeconds(s) - 0.35;
  const step = dur / Math.max(1, toks.length);
  return toks.map((text, i) => ({ text, start: i * step, end: (i + 1) * step }));
};

/**
 * When the proof (headline card + article image) comes into the hook. The first seconds belong to one full-bleed
 * moving map and one big line of text: stacked cards up front read as an article screenshot and get swiped
 * (Dec 2026 IG data: 64% skip on the stacked opening vs 37% on a full-bleed map).
 */
export const hookCardAt = (hookFrames: number): number =>
  Math.round(Math.min(Math.max(3.2 * 30, hookFrames * 0.45), Math.max(3.2 * 30, hookFrames - 1.2 * 30)));
