import React from "react";
import {
  AbsoluteFill, Audio, Img, interpolate, Loop, OffthreadVideo, Sequence, spring, staticFile,
  useCurrentFrame, useVideoConfig,
} from "remotion";
import type { BRoll, Camera, Music, PopUp, SoundEffect } from "../edl.types";
import { cameraAt, cameraStyle, cameraStyleAt, panPlan, panProgress, type PanSlot } from "./motion";
import type { Theme } from "../formats/clean-bold-v1/theme";
import { LogoTile, stripMarks } from "./notebook/hand";
import { cardBox } from "../graphics/primitives";

const lib = (p: string) => staticFile(`library/${p}`);
const f = (s: number, fps: number) => Math.round(s * fps);
export const isStill = (p: string) => /\.(png|jpe?g|webp|gif)$/i.test(p);

// A transparent overlay asset drawn as a bare sticker: a still (png/webp/gif) or a video with alpha (webm). A video ends where the file does, so the planner caps its length.
export const StickerAsset: React.FC<{ src: string; size: number }> = ({ src, size }) =>
  isStill(src)
    ? <Img src={lib(src)} style={{ width: size, height: size, objectFit: "contain" }} />
    : <OffthreadVideo transparent muted src={lib(src)} style={{ width: size, height: size, objectFit: "contain" }} />;

// Slow push-in with a drift whose direction alternates per clip, so stills don't feel frozen.
const KenBurns: React.FC<{ src: string; len: number; index: number; still?: boolean }> = ({ src, len, index, still }) => {
  const frame = useCurrentFrame();
  const p = still ? 0 : interpolate(frame, [0, Math.max(1, len)], [0, 1], { extrapolateRight: "clamp" });
  const dir = index % 2 === 0 ? 1 : -1;
  return (
    <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover",
      transform: `scale(${1 + 0.08 * p}) translateX(${dir * 2 * p}%)` }} />
  );
};

// A screen recording seen through a virtual camera that pans and zooms (BRoll.camera). Frames inside the b-roll's
// Sequence start at 0, and camera key times are measured from the start of the slot, so they line up.
const CameraVideo: React.FC<{ b: BRoll; camera: Camera }> = ({ b, camera }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const view = cameraAt(camera, frame / fps);
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <OffthreadVideo muted src={lib(b.asset)} trimBefore={Math.round((b.src_start ?? 0) * fps)}
        style={{ ...cameraStyle(view, camera), objectFit: "fill" }} />
    </AbsoluteFill>
  );
};

const BRollClip: React.FC<{ b: BRoll; theme: Theme; len: number; index: number }> = ({ b, theme, len, index }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const animate = theme.motion.transitions && !theme.broll.cut;
  const inP = animate ? spring({ frame, fps, config: { damping: 18, stiffness: 180 } }) : 1;
  const out = animate ? interpolate(frame, [len - 4, len], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 1;
  const video = isStill(b.asset) ? (
    <KenBurns src={lib(b.asset)} len={len} index={index} still={!animate} />
  ) : b.camera ? (
    <CameraVideo b={b} camera={b.camera} />
  ) : (
    <OffthreadVideo muted src={lib(b.asset)} trimBefore={Math.round((b.src_start ?? 0) * fps)}
      style={{ width: "100%", height: "100%", objectFit: "cover" }} />
  );
  if (b.mode === "split") {
    const m = theme.broll.splitMargin;
    return (
      <AbsoluteFill style={{ ...cardBox({ ...theme, broll: { ...theme.broll, splitMargin: m } }, height), opacity: out }}>
        <div style={{ width: "100%", height: "100%", borderRadius: theme.broll.splitRadius, overflow: "hidden",
          transform: `translateY(${(1 - inP) * -60}px)`, boxShadow: "0 20px 60px rgba(0,0,0,.5)" }}>
          {video}
        </div>
      </AbsoluteFill>
    );
  }
  if (b.mode === "behind" && b.camera && width / b.camera.aspect < height - 1) {
    // A screen recording behind the speaker. The speaker covers the lower part of the frame, so the camera is planned
    // for the strip above their head (its height comes from the camera's aspect, which the planner set for exactly
    // that): whatever it aims at is in view. The recording is drawn at that scale over the WHOLE frame, so it carries
    // on behind the speaker with no edge; where the recording itself runs out, a soft copy of it (same tone, so the join disappears) fills the frame.
    const view = cameraAt(b.camera, frame / fps);
    const src = lib(b.asset), trim = Math.round((b.src_start ?? 0) * fps);
    return (
      <AbsoluteFill style={{ opacity: Math.min(inP * 1.5, 1) * out, backgroundColor: "#0b0b0b", overflow: "hidden" }}>
        <AbsoluteFill style={{ filter: "blur(48px)", transform: "scale(1.25)" }}>
          <OffthreadVideo muted src={src} trimBefore={trim} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </AbsoluteFill>
        <AbsoluteFill style={{ overflow: "hidden" }}>
          <OffthreadVideo muted src={src} trimBefore={trim}
            style={{ ...cameraStyleAt(view, b.camera, { w: width, h: width / b.camera.aspect }), objectFit: "fill" }} />
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }
  return <AbsoluteFill style={{ opacity: Math.min(inP * 1.5, 1) * out, transform: `scale(${1.08 - 0.08 * inP})` }}>{video}</AbsoluteFill>;
};

// Slides a clip sideways while it pans in from the right and/or leaves to the left (theme.broll.pan; see panPlan).
const PanMove: React.FC<{ slot: PanSlot; frames: number; children: React.ReactNode }> = ({ slot, frames, children }) => {
  const frame = useCurrentFrame();
  const { width } = useVideoConfig();
  const x = (slot.panIn ? (1 - panProgress(frame, 0, frames)) * width : 0)
    - (slot.outFrom >= 0 ? panProgress(frame, slot.outFrom, frames) * width : 0);
  return <AbsoluteFill style={{ transform: x ? `translateX(${x}px)` : undefined }}>{children}</AbsoluteFill>;
};

export const BRollLayer: React.FC<{ items: BRoll[]; theme: Theme }> = ({ items, theme }) => {
  const { fps } = useVideoConfig();
  const pan = theme.broll.pan;
  const plan = panPlan(items, fps, pan);
  const panFrames = pan ? Math.max(1, Math.round(pan.seconds * fps)) : 0;
  return (
    <>
      {items.map((b, i) => {
        const len = f(b.end, fps) - f(b.start, fps);
        const clip = <BRollClip b={b} theme={theme} len={len} index={i} />;
        const moves = plan[i].panIn || plan[i].outFrom >= 0;
        return (
          <Sequence key={i} from={f(b.start, fps)} durationInFrames={len + plan[i].extra}>
            {moves ? <PanMove slot={plan[i]} frames={panFrames}>{clip}</PanMove> : clip}
          </Sequence>
        );
      })}
    </>
  );
};

const PopUpCard: React.FC<{ p: PopUp; theme: Theme; len: number }> = ({ p, theme, len }) => {
  const frame = useCurrentFrame();
  const { fps, height } = useVideoConfig();
  const animate = theme.motion.transitions;
  const pop = animate ? spring({ frame, fps, config: { damping: 10, stiffness: 260, mass: 0.6 } }) : 1;
  const out = animate ? interpolate(frame, [len - 5, len], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 1;
  const top = ({ top: 0.14, center: 0.4, bottom: 0.52 } as Record<string, number>)[p.position ?? "top"] ?? 0.14;
  const s = theme.popup;
  let body: React.ReactNode;
  // Notebook-only kinds degrade gracefully here: phone -> plain media, logo -> tile, title/statement -> text card.
  if (p.kind === "logo") {
    body = p.content.startsWith("si:") ? <LogoTile slug={p.content} size={180} /> : <StickerAsset src={p.content} size={260} />;
  } else if (p.kind === "video" || (p.kind === "phone" && !isStill(p.content))) {
    body = (
      <div style={{ width: 760, aspectRatio: "16 / 10", borderRadius: s.radius, overflow: "hidden",
        border: `8px solid ${s.accent}`, boxShadow: "0 20px 60px rgba(0,0,0,.5)" }}>
        <OffthreadVideo muted src={lib(p.content)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
      </div>
    );
  } else if (p.kind === "image" || p.kind === "phone") {
    body = <Img src={lib(p.content)} style={{ maxWidth: 640, maxHeight: 520, borderRadius: s.radius }} />;
  } else if (p.kind === "emoji") {
    body = <span style={{ fontSize: s.fontSize * 2.2 }}>{p.content}</span>;
  } else {
    body = (
      <div style={{ background: s.background, color: s.color, fontFamily: theme.font, fontWeight: 900,
        fontSize: s.fontSize, padding: "18px 40px", borderRadius: s.radius, borderBottom: `10px solid ${s.accent}`,
        textTransform: "uppercase", textAlign: "center", maxWidth: 900 }}>
        {stripMarks(p.content)}
      </div>
    );
  }
  return (
    <AbsoluteFill style={{ top: top * height, height: "auto", alignItems: "center" }}>
      <div style={{ transform: `scale(${pop * out}) rotate(${(1 - pop) * -8}deg)` }}>{body}</div>
    </AbsoluteFill>
  );
};

export const PopUpLayer: React.FC<{ items: PopUp[]; theme: Theme }> = ({ items, theme }) => {
  const { fps } = useVideoConfig();
  return (
    <>
      {items.map((p, i) => {
        const len = f(p.end, fps) - f(p.start, fps);
        return (
          <Sequence key={i} from={f(p.start, fps)} durationInFrames={len}>
            <PopUpCard p={p} theme={theme} len={len} />
          </Sequence>
        );
      })}
    </>
  );
};

// `lead` is the cold open's length: the card is up from the first frame and stays for the usual time after speech starts.
export const Hook: React.FC<{ text: string; theme: Theme; lead?: number }> = ({ text, theme, lead = 0 }) => {
  const frame = useCurrentFrame();
  const { fps, height } = useVideoConfig();
  const len = Math.round((theme.hook.seconds + lead) * fps);
  if (!text || frame >= len) return null;
  const animate = theme.motion.transitions;
  const inP = animate ? spring({ frame, fps, config: { damping: 14 } }) : 1;
  const out = animate ? interpolate(frame, [len - 6, len], [1, 0], { extrapolateLeft: "clamp" }) : 1;
  return (
    <AbsoluteFill style={{ top: height * 0.1, height: "auto", alignItems: "center", padding: "0 60px" }}>
      <div style={{ background: theme.hook.background, color: theme.hook.color, fontFamily: theme.font,
        fontWeight: 900, fontSize: theme.hook.fontSize, padding: "16px 32px", borderRadius: 16, textAlign: "center",
        textTransform: "uppercase", lineHeight: 1.1, opacity: out, transform: `translateY(${(1 - inP) * -40}px)` }}>
        {stripMarks(text)}
      </div>
    </AbsoluteFill>
  );
};

export const ProgressBar: React.FC<{ theme: Theme }> = ({ theme }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  return (
    <AbsoluteFill style={{ top: "auto", bottom: 0, height: theme.progressBar.height }}>
      <div style={{ width: `${(frame / durationInFrames) * 100}%`, height: "100%", background: theme.progressBar.color }} />
    </AbsoluteFill>
  );
};

export const AudioLayer: React.FC<{ sfx: SoundEffect[]; music?: Music | null }> = ({ sfx, music }) => {
  const { fps, durationInFrames } = useVideoConfig();
  return (
    <>
      {sfx.map((s, i) => (
        <Sequence key={i} from={f(s.start, fps)}>
          <Audio src={lib(s.asset)} volume={s.volume ?? 0.6} />
        </Sequence>
      ))}
      {music ? (
        <Loop durationInFrames={durationInFrames}>
          <Audio src={lib(music.asset)} volume={music.volume ?? 0.12} loop />
        </Loop>
      ) : null}
    </>
  );
};

