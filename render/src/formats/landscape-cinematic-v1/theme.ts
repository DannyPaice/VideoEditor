// landscape-cinematic-v1: landscape-v1 for a cinematic edit. Captions change with the shot: smaller and low in the
// frame over full-frame b-roll (like film subtitles), normal on the speaker, and bigger during a punch-in.
import { theme as land } from "../landscape-v1/theme";
import type { Theme } from "../clean-bold-v1/theme";

export const theme: Theme = {
  ...land,
  captions: {
    ...land.captions,
    byShot: {
      broll: { scale: 0.62, top: 0.86 },
      zoom: { scale: 1.3, top: 0.74 },
    },
  },
};
