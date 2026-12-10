import { interpolate } from "remotion";

/** Frames of fade at each end of a scene clip. Five frames is about a sixth of a second. */
export const JOIN_FRAMES = 5;

const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };

/** Fade a scene out, and fade in only when this scene follows another. The open of the video stays at full level. */
export function edgeVolume(frame: number, durationInFrames: number, fadeIn = true): number {
  const inn = fadeIn ? interpolate(frame, [0, JOIN_FRAMES], [0, 1], clamp) : 1;
  const out = interpolate(frame, [Math.max(0, durationInFrames - JOIN_FRAMES), durationInFrames], [1, 0], clamp);
  return Math.min(inn, out);
}
