import React from "react";
import { OffthreadVideo, interpolate, staticFile, useCurrentFrame } from "remotion";

/**
 * A drawn beat (capmap/drawn.py): Opus 5.6 wrote the animation for one sentence, the Animate skill rendered it to an
 * MP4 the length of the sentence, full frame on the same beige paper. It plays over the page in place of the template
 * diagram, which stays underneath, and Simon and the captions play over it. Silent; a short fade each end.
 */
export const DrawnBeat: React.FC<{ src: string; frames: number }> = ({ src, frames }) => {
  const f = useCurrentFrame();
  const fade = Math.min(5, Math.floor(frames / 4));
  const opacity = interpolate(f, [0, fade, frames - fade, frames], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div style={{ position: "absolute", inset: 0, opacity }}>
      <OffthreadVideo src={staticFile(src)} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
    </div>
  );
};
