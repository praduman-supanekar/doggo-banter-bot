import React from "react";
import { AbsoluteFill, Audio, Img, OffthreadVideo, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";

export interface BanterLine {
  index: number;
  speaker: "A" | "B";
  text: string;
  emotion: string;
  emoji: string;
  startSec: number;
  endSec: number;
  imageSrc?: string;
  videoSrc?: string;
  clipStartSec?: number;
}

export interface BanterProps {
  durationSec: number;
  audioUrl: string;
  brandTag: string;
  lines: BanterLine[];
}

const THEMES = [
  { bg: "#FFFFFF", handle: "#222222", capA: "#FFE600", capB: "#FFFFFF", radius: 8 },
  { bg: "#FAF6EE", handle: "#2B2620", capA: "#FFD43B", capB: "#74F2CE", radius: 18 },
  { bg: "#11131A", handle: "#CBD5E1", capA: "#FFE600", capB: "#38BDF8", radius: 16 },
];

function pickThemeIndex(seed: string): number {
  let h = 0;
  for (let i = 0; i < seed.length; i++) {
    h = (h * 31 + seed.charCodeAt(i)) >>> 0;
  }
  return h % THEMES.length;
}

export const BanterShort: React.FC<BanterProps> = ({ audioUrl, brandTag, lines }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const sec = frame / fps;

  const theme = THEMES[pickThemeIndex(lines[0]?.text || "doggo")];

  const active =
    lines.find((l) => sec >= l.startSec && sec <= l.endSec + 0.14) ||
    lines[lines.length - 1] || {
      index: 0,
      speaker: "A",
      text: "",
      emotion: "smug",
      emoji: "",
      startSec: 0,
      endSec: 1,
      imageSrc: "",
    };

  const activeStartFrame = Math.max(0, Math.floor(active.startSec * fps));
  const localFrame = Math.max(0, frame - activeStartFrame);
  const pop = spring({ frame: localFrame, fps, config: { damping: 14, stiffness: 210 } });
  const punchFrame = Math.round(fps * 3.0);
  const punch = interpolate(frame, [punchFrame - 4, punchFrame, punchFrame + 10], [0, 0.035, 0.0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const scale = interpolate(pop, [0, 1], [1.045, 1.0]) + punch;
  const captionScale = interpolate(pop, [0, 1], [0.92, 1.0]);
  const capColor = active.speaker === "A" ? theme.capA : theme.capB;

  return (
    <AbsoluteFill style={{ backgroundColor: theme.bg, justifyContent: "center", alignItems: "center" }}>
      {audioUrl ? <Audio src={staticFile(audioUrl)} /> : null}

      <div
        style={{
          width: 920,
          height: 1180,
          position: "relative",
          overflow: "hidden",
          backgroundColor: "#141414",
          borderRadius: theme.radius,
        }}
      >
        {active.videoSrc ? (
          <Sequence key={active.index} from={activeStartFrame} layout="none">
            <OffthreadVideo
              src={staticFile(active.videoSrc)}
              startFrom={Math.max(0, Math.floor((active.clipStartSec || 0) * fps))}
              muted
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                transform: `scale(${scale})`,
              }}
            />
          </Sequence>
        ) : active.imageSrc ? (
          <Img
            src={staticFile(active.imageSrc)}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              transform: `scale(${scale})`,
            }}
          />
        ) : null}

        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            bottom: 0,
            height: 290,
            background: "linear-gradient(to top, rgba(0,0,0,0.72), rgba(0,0,0,0))",
          }}
        />

        <div
          style={{
            position: "absolute",
            left: 36,
            right: 36,
            bottom: 58,
            textAlign: "center",
            transform: `scale(${captionScale})`,
          }}
        >
          <span
            style={{
              fontFamily: "DejaVu Sans, Arial, sans-serif",
              fontWeight: 900,
              fontSize: 54,
              lineHeight: 1.24,
              color: capColor,
              WebkitTextStroke: "3px #000000",
              textShadow: "0 4px 14px rgba(0,0,0,0.95)",
              display: "inline-block",
            }}
          >
            {active.text} {active.emoji}
          </span>
        </div>
      </div>

      <div
        style={{
          marginTop: 28,
          fontFamily: "DejaVu Sans, Arial, sans-serif",
          fontSize: 34,
          fontWeight: 600,
          color: theme.handle,
          letterSpacing: 0.4,
        }}
      >
        {brandTag || "@DoggoLogic"}
      </div>
    </AbsoluteFill>
  );
};
