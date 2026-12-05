import React from "react";
import { AbsoluteFill } from "remotion";
import { Episode } from "./types";

/** Background only: the satellite globe fills the frame, and captions own the top. */
export const Frame: React.FC<{ ep: Episode; children: React.ReactNode }> = ({ children }) => (
  <AbsoluteFill style={{ background: "radial-gradient(120% 80% at 50% 35%, #0A1424 0%, #03060B 70%)" }}>{children}</AbsoluteFill>
);
