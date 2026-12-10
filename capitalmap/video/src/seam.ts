import { interpolate } from "remotion";

/** Frames of fade at each end of a scene clip. Five frames is about a sixth of a second. */
export const JOIN_FRAMES = 5;

const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };

/** Fade the scene audio in and out so a join is not a hard cut onto the next clip's attack. */
export function edgeVolume(frame: number, durationInFrames: number): number {
  const inn = interpolate(frame, [0, JOIN_FRAMES], [0, 1], clamp);
  const out = interpolate(frame, [Math.max(0, durationInFrames - JOIN_FRAMES), durationInFrames], [1, 0], clamp);
  return Math.min(inn, out);
}
