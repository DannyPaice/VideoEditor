// Notebook-format hook and pop-ups: paper title cards with marker highlights, big statements,
// bobbing logo stickers and tilted phone mockups. Everything bounces in and tilts a little (playful).
import React from "react";
import {
  AbsoluteFill, Img, interpolate, OffthreadVideo, Sequence, spring, staticFile, useCurrentFrame, useVideoConfig,
} from "remotion";
import type { PopUp } from "../../edl.types";
import type { Theme } from "../../formats/clean-bold-v1/theme";
import { isStill, StickerAsset } from "../Overlays";
import { FAST, jitter, LogoTile, Marker, nb, parseMarked, Scribble } from "./hand";

const lib = (p: string) => staticFile(`library/${p}`);
const accent = (s: ReturnType<typeof nb>): React.CSSProperties => ({
  fontFamily: s.accentFont, fontStyle: s.accentStyle, fontWeight: s.accentWeight, fontSize: "1.08em",
});
const f = (s: number, fps: number) => Math.round(s * fps);

const useBounce = (len: number, delay = 0) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame: frame - delay, fps, config: FAST });
  const out = interpolate(frame, [len - 4, len], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return { pop, out, frame, fps };
};

/** Paper card with handwritten text; *words* get a marker swipe in the accent colours, in turn. */
export const TitleCard: React.FC<{ text: string; theme: Theme; fontSize: number; tilt: number; frame: number; fps: number }> = ({
  text, theme, fontSize, tilt, frame, fps,
}) => {
  const s = nb(theme);
  return (
    <div style={{ background: s.paper, color: s.ink, fontFamily: s.display, fontWeight: s.weight, fontSize, lineHeight: 1.1,
      padding: "26px 44px 30px", borderRadius: s.radius, boxShadow: s.shadow, textAlign: "center", maxWidth: 940,
      transform: `rotate(${tilt}deg)` }}>
      {parseMarked(text).map((p, i) =>
        p.marked ? (
          <Marker key={i} seed={i} color={s.accents[p.n % s.accents.length]}
            progress={interpolate(frame, [3 + p.n * 2, 8 + p.n * 2], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })}>
            <span style={accent(s)}>{p.text}</span>
          </Marker>
        ) : (
          <span key={i}>{p.text}</span>
        ),
      )}
    </div>
  );
};

export const NotebookHook: React.FC<{ text: string; theme: Theme; lead?: number }> = ({ text, theme, lead = 0 }) => {
  const { fps, height } = useVideoConfig();
  const len = Math.round((theme.hook.seconds + lead) * fps); // `lead`: the cold open's length
  const { pop, out, frame } = useBounce(len);
  if (!text || frame >= len) return null;
  return (
    <AbsoluteFill style={{ top: height * (theme.layout.safeTop ?? 0.07), height: "auto", alignItems: "center", padding: "0 50px" }}>
      <div style={{ opacity: out, transform: `translateY(${(1 - pop) * -80}px) scale(${0.8 + 0.2 * pop})` }}>
        <TitleCard text={text} theme={theme} fontSize={theme.hook.fontSize} tilt={-2} frame={frame} fps={fps} />
      </div>
    </AbsoluteFill>
  );
};

// Where each position sits (fractions of the frame), for stickers and phones.
const SPOT: Record<string, [number, number]> = {
  top: [0.5, 0.16], center: [0.5, 0.4], bottom: [0.5, 0.56], "top-left": [0.2, 0.2], "top-right": [0.8, 0.2],
  "bottom-left": [0.2, 0.52], "bottom-right": [0.8, 0.52],
};

const Statement: React.FC<{ p: PopUp; theme: Theme; len: number }> = ({ p, theme, len }) => {
  const s = nb(theme);
  const { out, frame, fps } = useBounce(len);
  const { height } = useVideoConfig();
  // One line per sentence chunk the writer put on its own line, else split into ~3-word lines.
  const lines = p.content.includes("\n")
    ? p.content.split("\n")
    : p.content.split(" ").reduce<string[]>((acc, w, i) => (i % 3 === 0 ? [...acc, w] : [...acc.slice(0, -1), `${acc[acc.length - 1]} ${w}`]), []);
  let marks = 0;
  return (
    <AbsoluteFill style={{ opacity: out }}>
      <AbsoluteFill style={{ background: `rgba(0,0,0,${s.dim * Math.min(1, frame / 3)})` }} />
      <AbsoluteFill style={{ top: height * 0.1, padding: "0 70px", height: "auto" }}>
        {lines.map((line, li) => {
          const pop = spring({ frame: frame - li * 2, fps, config: FAST });
          return (
            <div key={li} style={{ fontFamily: s.display, fontWeight: s.weight, fontSize: 112, lineHeight: 1.04, color: "#FFFFFF",
              textShadow: "0 6px 0 rgba(0,0,0,.28)", transform: `translateX(${(1 - pop) * -90}px) rotate(${jitter(li) * 1.5}deg)`,
              opacity: pop }}>
              {parseMarked(line).map((piece, i) => {
                if (!piece.marked) return <span key={i}>{piece.text}</span>;
                const color = s.accents[marks++ % s.accents.length];
                return (
                  <span key={i} style={{ color, position: "relative", display: "inline-block", ...accent(s) }}>
                    {piece.text}
                    <Scribble color={color} progress={interpolate(frame, [4 + li * 2, 10 + li * 2], [0, 1], {
                      extrapolateLeft: "clamp", extrapolateRight: "clamp" })} />
                  </span>
                );
              })}
            </div>
          );
        })}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const Sticker: React.FC<{ p: PopUp; index: number; len: number }> = ({ p, index, len }) => {
  const { pop, out, frame, fps } = useBounce(len);
  const { width, height } = useVideoConfig();
  const [x, y] = SPOT[p.position ?? "top-right"] ?? SPOT["top-right"];
  const tilt = jitter(index) * 10;
  const bob = Math.sin((frame / fps) * 3 + index) * 8;
  const asset = !p.content.startsWith("si:"); // an overlays/ file (a mascot) instead of a brand icon: drawn bare, bigger
  const size = asset ? 300 : 170;
  return (
    <AbsoluteFill>
      <div style={{ position: "absolute", left: x * width - size / 2, top: y * height - size / 2 + bob, opacity: out,
        transform: `scale(${pop}) rotate(${tilt * pop}deg)` }}>
        {asset ? <StickerAsset src={p.content} size={size} /> : <LogoTile slug={p.content} size={size} />}
      </div>
    </AbsoluteFill>
  );
};

const Phone: React.FC<{ p: PopUp; index: number; len: number }> = ({ p, index, len }) => {
  const { pop, out, frame, fps } = useBounce(len);
  const { width, height } = useVideoConfig();
  const [x, y] = SPOT[p.position ?? "top-right"] ?? SPOT["top-right"];
  const w = 400;
  const h = w * 2.05;
  const side = x < 0.5 ? -1 : 1;
  const left = Math.min(Math.max(x * width - w / 2, 70), width - w - 70);
  const top = Math.max(y * height - h / 2, 60) + Math.sin((frame / fps) * 2 + index) * 6;
  const screen = isStill(p.content)
    ? <Img src={lib(p.content)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
    : <OffthreadVideo muted src={lib(p.content)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />;
  return (
    <AbsoluteFill>
      <div style={{ position: "absolute", left, top, width: w, height: h, opacity: out, borderRadius: 64,
        background: "#0E0E10", padding: 14, boxShadow: "0 30px 80px rgba(0,0,0,.55), inset 0 0 0 3px #3A3A3E",
        transform: `translateY(${(1 - pop) * 160}px) rotate(${side * (7 + jitter(index) * 2) * pop}deg)` }}>
        <div style={{ width: "100%", height: "100%", borderRadius: 52, overflow: "hidden", position: "relative", background: "#000" }}>
          {screen}
          <div style={{ position: "absolute", top: 14, left: "50%", width: 110, height: 32, marginLeft: -55,
            borderRadius: 20, background: "#000" }} />
        </div>
      </div>
    </AbsoluteFill>
  );
};

const Card: React.FC<{ p: PopUp; theme: Theme; index: number; len: number }> = ({ p, theme, index, len }) => {
  const { pop, out, frame, fps } = useBounce(len);
  const { height } = useVideoConfig();
  const s = nb(theme);
  const top = { top: 0.12, center: 0.36, bottom: 0.5 }[p.position as "top"] ?? 0.12;
  const tilt = jitter(index) * 3;
  let body: React.ReactNode;
  if (p.kind === "emoji") {
    body = <span style={{ fontSize: 190 }}>{p.content}</span>;
  } else if (p.kind === "image" || p.kind === "video") {
    body = (
      <div style={{ width: 760, aspectRatio: "16 / 10", borderRadius: s.radius, overflow: "hidden", border: `10px solid ${s.paper}`,
        boxShadow: s.shadow, transform: `rotate(${tilt}deg)` }}>
        {p.kind === "video"
          ? <OffthreadVideo muted src={lib(p.content)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          : <Img src={lib(p.content)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />}
      </div>
    );
  } else {
    // text and title: a paper card (text gets a smaller one)
    body = <TitleCard text={p.content} theme={theme} fontSize={p.kind === "title" ? theme.hook.fontSize : theme.popup.fontSize}
      tilt={tilt} frame={frame} fps={fps} />;
  }
  return (
    <AbsoluteFill style={{ top: top * height, height: "auto", alignItems: "center", padding: "0 50px" }}>
      <div style={{ opacity: out, transform: `scale(${0.6 + 0.4 * pop}) rotate(${(1 - pop) * -10}deg)` }}>{body}</div>
    </AbsoluteFill>
  );
};

export const NotebookPopUpLayer: React.FC<{ items: PopUp[]; theme: Theme }> = ({ items, theme }) => {
  const { fps } = useVideoConfig();
  return (
    <>
      {items.map((p, i) => {
        const len = f(p.end, fps) - f(p.start, fps);
        if (len <= 0) return null;
        const body =
          p.kind === "logo" ? <Sticker p={p} index={i} len={len} />
          : p.kind === "phone" ? <Phone p={p} index={i} len={len} />
          : p.kind === "statement" ? <Statement p={p} theme={theme} len={len} />
          : <Card p={p} theme={theme} index={i} len={len} />;
        return <Sequence key={i} from={f(p.start, fps)} durationInFrames={len}>{body}</Sequence>;
      })}
    </>
  );
};
