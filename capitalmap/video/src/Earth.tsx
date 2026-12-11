import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import { cancelRender, continueRender, delayRender, staticFile } from "remotion";
import { W } from "./theme";

// NASA Blue Marble (public domain), equirectangular. Decoded once per tab, then sampled per frame.
type Tex = { data: Uint8ClampedArray; w: number; h: number };
let texPromise: Promise<Tex> | null = null;
const loadTexture = (): Promise<Tex> => {
  if (!texPromise) {
    texPromise = new Promise((resolve, reject) => {
      const img = new Image();
      img.crossOrigin = "anonymous";
      img.onload = () => {
        const c = document.createElement("canvas");
        c.width = img.naturalWidth;
        c.height = img.naturalHeight;
        const ctx = c.getContext("2d")!;
        ctx.drawImage(img, 0, 0);
        resolve({ data: ctx.getImageData(0, 0, c.width, c.height).data, w: c.width, h: c.height });
      };
      img.onerror = () => reject(new Error("could not load earth texture"));
      img.src = staticFile("earth/blue-marble.jpg");
    });
  }
  return texPromise;
};

const SCALE = 2; // draw at half resolution and let CSS scale it up: 4x fewer pixels, and the texture is soft anyway
const D2R = Math.PI / 180;

/**
 * A satellite-imagery globe: orthographic projection of the Blue Marble texture, kept bright and saturated.
 * Pixels past the disc repeat the limb, so the frame never shows the globe edge or the space around it.
 */
export const Earth: React.FC<{ center: [number, number]; R: number; cy: number; height: number; darken?: number; width?: number; cx?: number; sat?: number; gain?: number }> = ({
  center,
  R,
  cy,
  height,
  darken = 0.18,
  width = W,
  cx: cxProp,
  sat = 1.35,
  gain = 1,
}) => {
  const ref = useRef<HTMLCanvasElement>(null);
  const [tex, setTex] = useState<Tex | null>(null);
  const [handle] = useState(() => delayRender("earth texture"));

  useEffect(() => {
    loadTexture()
      .then((t) => {
        setTex(t);
        continueRender(handle);
      })
      .catch((e) => cancelRender(e));
  }, [handle]);

  useLayoutEffect(() => {
    if (!tex || !ref.current) return;
    const cw = width / SCALE;
    const ch = Math.ceil(height / SCALE);
    const ctx = ref.current.getContext("2d")!;
    const out = ctx.createImageData(cw, ch);
    const o = out.data;
    const lon0 = center[0] * D2R;
    const lat0 = center[1] * D2R;
    const s0 = Math.sin(lat0);
    const c0 = Math.cos(lat0);
    const { data, w, h } = tex;
    const cx = cxProp ?? width / 2;
    for (let j = 0; j < ch; j++) {
      let py = (cy - (j * SCALE + SCALE / 2)) / R;
      for (let i = 0; i < cw; i++) {
        let px = (i * SCALE + SCALE / 2 - cx) / R;
        let r2 = px * px + py * py;
        const k = (j * cw + i) * 4;
        if (r2 >= 1) {
          // Off the globe: space, with a thin glow at the limb. (Clamping to the limb here smeared the edge pixels
          // into vertical streaks wherever the globe doesn't fill the frame: the roundup's wide shots, Dec 11.)
          const gap = (Math.sqrt(r2) - 1) * R;
          const glow = Math.max(0, 1 - gap / 70) ** 2;
          o[k] = 5 + 40 * glow;
          o[k + 1] = 7 + 80 * glow;
          o[k + 2] = 11 + 130 * glow;
          o[k + 3] = 255;
          continue;
        }
        const z = Math.sqrt(Math.max(0, 1 - r2));
        const lat = Math.asin(z * s0 + py * c0);
        let lon = lon0 + Math.atan2(px, z * c0 - py * s0);
        lon = ((lon / D2R + 540) % 360) - 180;
        // Bilinear sample.
        const u = ((lon + 180) / 360) * w - 0.5;
        const v = ((90 - lat / D2R) / 180) * h - 0.5;
        const x0 = Math.floor(u);
        const y0 = Math.max(0, Math.min(h - 2, Math.floor(v)));
        const fx = u - x0;
        const fy = Math.max(0, Math.min(1, v - y0));
        const xa = ((x0 % w) + w) % w;
        const xb = (xa + 1) % w;
        const a = (y0 * w + xa) * 4;
        const b = (y0 * w + xb) * 4;
        const c = ((y0 + 1) * w + xa) * 4;
        const d = ((y0 + 1) * w + xb) * 4;
        // Darker toward the limb, like light falling off over the horizon.
        const limb = (1 - darken * (1 - Math.pow(z, 0.45))) * gain;
        const rgb = [0, 1, 2].map((q) => {
          const top = data[a + q] + (data[b + q] - data[a + q]) * fx;
          const bot = data[c + q] + (data[d + q] - data[c + q]) * fx;
          return (top + (bot - top) * fy) * limb;
        });
        const avg = (rgb[0] + rgb[1] + rgb[2]) / 3;
        for (let q = 0; q < 3; q++) o[k + q] = Math.max(0, Math.min(255, avg + (rgb[q] - avg) * sat));
        o[k + 3] = 255;
      }
    }
    ctx.putImageData(out, 0, 0);
  }, [tex, center[0], center[1], R, cy, cxProp, width, height, darken, sat, gain]);

  return (
    <canvas
      ref={ref}
      width={width / SCALE}
      height={Math.ceil(height / SCALE)}
      style={{ position: "absolute", left: 0, top: 0, width, height, imageRendering: "auto" }}
    />
  );
};
