import React from "react";
import { Audio, staticFile } from "remotion";
import { MusicBed as Bed } from "./types";

/** Loops under the narration. `volume` is already the ducked level, about -22 dB. */
export const Music: React.FC<{ music?: Bed }> = ({ music }) =>
  music?.src ? <Audio src={staticFile(music.src)} volume={music.volume} loop /> : null;
