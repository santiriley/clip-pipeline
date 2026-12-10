import React from "react";
import { AbsoluteFill } from "remotion";
import { Episode } from "./types";

/** The satellite fills the frame. No black field behind it. */
export const Frame: React.FC<{ ep: Episode; children: React.ReactNode }> = ({ children }) => (
  <AbsoluteFill style={{ background: "transparent" }}>{children}</AbsoluteFill>
);
