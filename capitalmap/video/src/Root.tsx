import React from "react";
import { Composition } from "remotion";
import { CapitalMap } from "./CapitalMap";
import sample from "../sample-episode.json";
import { FPS, H, W } from "./theme";
import { layout } from "./timing";
import { Episode } from "./types";

export const RemotionRoot: React.FC = () => (
  <Composition
    id="CapitalMap"
    component={CapitalMap as unknown as React.FC<Record<string, unknown>>}
    width={W}
    height={H}
    fps={FPS}
    durationInFrames={300}
    defaultProps={sample as unknown as Record<string, unknown>}
    calculateMetadata={({ props }) => ({ durationInFrames: layout(props as unknown as Episode).total })}
  />
);
