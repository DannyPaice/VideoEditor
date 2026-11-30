import React from "react";
import { Sequence, useVideoConfig } from "remotion";
import type { Graphic } from "../edl.types";
import { generated } from "../generated";
import { ArrayGraphic } from "./ArrayGraphic";
import { BstGraphic } from "./BstGraphic";
import { CodeGraphic } from "./CodeGraphic";
import { FlowGraphic } from "./FlowGraphic";
import { StackGraphic } from "./StackGraphic";
import { ChipsGraphic } from "./ChipsGraphic";
import { TogglesGraphic } from "./TogglesGraphic";
import { FormatTheme, theme as defaultTheme } from "./primitives";
import type { Theme } from "../formats/clean-bold-v1/theme";

/** Props every graphic receives. `offset` = graphic start (s); ops/beats are absolute output times. */
export type GraphicProps<S> = { spec: S; offset: number; len: number };

const GraphicSwitch: React.FC<{ g: Graphic; len: number }> = ({ g, len }) => {
  const props = { offset: g.start, len };
  switch (g.spec.template) {
    case "bst": return <BstGraphic spec={g.spec} {...props} />;
    case "array": return <ArrayGraphic spec={g.spec} {...props} />;
    case "code": return <CodeGraphic spec={g.spec} {...props} />;
    case "flow": return <FlowGraphic spec={g.spec} {...props} />;
    case "stack": return <StackGraphic spec={g.spec} {...props} />;
    case "chips": return <ChipsGraphic spec={g.spec} {...props} />;
    case "toggles": return <TogglesGraphic spec={g.spec} {...props} />;
    case "custom": {
      const C = generated[g.spec.component];
      return C ? <C spec={g.spec} {...props} /> : null; // missing component: skip rather than fail the render
    }
  }
};

export const GraphicsLayer: React.FC<{ items: Graphic[]; theme?: Theme }> = ({ items, theme }) => {
  const { fps, durationInFrames } = useVideoConfig();
  return (
    <FormatTheme.Provider value={theme ?? defaultTheme}>
      {items.map((g, i) => {
        const from = Math.round(g.start * fps);
        const len = Math.round(g.end * fps) - from;
        return len > 0 ? (
          <Sequence key={i} from={from} durationInFrames={len}>
            {/* With focus (v3+), a card that runs to the last frame stays lit instead of fading with the video. */}
            <GraphicSwitch g={g} len={theme?.focus && from + len >= durationInFrames - 1 ? len + 30 : len} />
          </Sequence>
        ) : null;
      })}
    </FormatTheme.Provider>
  );
};
