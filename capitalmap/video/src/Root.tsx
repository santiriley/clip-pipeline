import React from "react";
import { Composition } from "remotion";
import { ILLOS } from "./scenes/Illustrations";
import { CapitalMap } from "./CapitalMap";
import { Carousel, SLIDES } from "./Carousel";
import { InvestorMap } from "./InvestorMap";
import { MoneyMap } from "./MoneyMap";
import { Roundup } from "./Roundup";
import { LH, LW, Longform } from "./Longform";
import { LongThumb, TH, TW } from "./LongThumb";
import sampleLong from "../sample-longform.json";
import sample from "../sample-episode.json";
import sampleInvestor from "../../samples/investor-map/episode.json";
import sampleMoney from "../../samples/money-map/episode.json";
import sampleRoundup from "../sample-roundup.json";
import { FPS, H, W } from "./theme";
import { layout } from "./timing";
import { Episode } from "./types";

export const RemotionRoot: React.FC = () => (
  <>
  {Object.entries(ILLOS).map(([k, Comp]) => (
    <Composition key={k} id={`Illo-${k}`} component={Comp} width={1920} height={1080} fps={30} durationInFrames={180} />
  ))}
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
  <Composition
    id="InvestorMap"
    component={InvestorMap as unknown as React.FC<Record<string, unknown>>}
    width={W}
    height={H}
    fps={FPS}
    durationInFrames={300}
    defaultProps={sampleInvestor as unknown as Record<string, unknown>}
    calculateMetadata={({ props }) => ({ durationInFrames: layout(props as unknown as Episode).total })}
  />
  <Composition
    id="MoneyMap"
    component={MoneyMap as unknown as React.FC<Record<string, unknown>>}
    width={W}
    height={H}
    fps={FPS}
    durationInFrames={300}
    defaultProps={sampleMoney as unknown as Record<string, unknown>}
    calculateMetadata={({ props }) => ({ durationInFrames: layout(props as unknown as Episode).total })}
  />
  <Composition
    id="Roundup"
    component={Roundup as unknown as React.FC<Record<string, unknown>>}
    width={W}
    height={H}
    fps={FPS}
    durationInFrames={300}
    defaultProps={sampleRoundup as unknown as Record<string, unknown>}
    calculateMetadata={({ props }) => ({ durationInFrames: layout(props as unknown as Episode).total })}
  />
  <Composition
    id="Longform"
    component={Longform as unknown as React.FC<Record<string, unknown>>}
    width={LW}
    height={LH}
    fps={FPS}
    durationInFrames={300}
    defaultProps={sampleLong as unknown as Record<string, unknown>}
    calculateMetadata={({ props }) => ({ durationInFrames: layout(props as unknown as Episode).total })}
  />
  <Composition
    id="LongThumb"
    component={LongThumb as unknown as React.FC<Record<string, unknown>>}
    width={TW}
    height={TH}
    fps={FPS}
    durationInFrames={1}
    defaultProps={sampleLong as unknown as Record<string, unknown>}
  />
  <Composition
    id="Carousel"
    component={Carousel as unknown as React.FC<Record<string, unknown>>}
    width={W}
    height={1350}
    fps={FPS}
    durationInFrames={SLIDES}
    defaultProps={sample as unknown as Record<string, unknown>}
  />
  </>
);
