# GlyphPress — launch video (30 s, energetic)

A ~30-second launch film for GlyphPress (1920×1080, 30 fps, H.264 + AAC),
rendered with [HyperFrames](https://github.com/heygen-com/hyperframes) from a
single HTML composition. Fast cuts, punchy type — no 7-second holds — and a
locally synthesized hype sound bed under the narration. The showcase PDF
inside the film is a real GlyphPress document built with the tool itself.

## Files

| File | What it is |
|---|---|
| `index.html` | The whole film: one root composition, 7 scenes (hook / tension / reveal / proof / payoff / claim / end card) |
| `SPEC.md` | Energetic 30 s director's brief: palette, type, motion, shots, QA frames |
| `narration.txt` | The spoken script (one energetic pass — "Reports used to be hand-drawn…") |
| `narration.mp3` | Generated voiceover (single-speaker TTS via Arena — script above) |
| `assets/page1.png` | Cover page of the showcase PDF (real output) |
| `assets/page2.png` | Data page of the showcase PDF (real output) |
| `assets/showcase.pdf` | The GlyphPress-built document shown in the film |
| `assets/*.ttf` | Bundled fonts (OFL) used by the composition |
| `vendor/gsap.min.js` | GSAP 3.15.0 (vendored offline; no CDN fetch) |
| `showcase_pdf.py` | Builds the showcase PDF (needs the glyphpress venv) |
| `render_pages.py` | Renders its pages to PNG with pypdfium2 |
| `glyphpress_launch.mp4` | The rendered film: 30.0 s, 900 frames, h264 + AAC (mix of `narration.mp3` + hype bed) |

## Scenes

| # | Window | Beat |
|---|---|---|
| 1 | 0–3.5 s | Hook: "Reports used to be hand-drawn." |
| 2 | 3.5–6.75 s | Tension: three pains struck out in 0.65 s stagger |
| 3 | 6.75–9.75 s | Reveal: Meet GlyphPress (pop + underline + badge) |
| 4 | 9.75–14.5 s | Proof: `pip install glyphpress` typed + the real README example |
| 5 | 14.5–20 s | Payoff: the data page + "Charts, KPIs, tables that break." |
| 6 | 20–23.5 s | Claim: "Generate, inspect and edit — in Python." |
| 7 | 23.5–30 s | End card: wordmark + install command + URLs (held) |

## Sound

- **Narration** (`narration.mp3`): one energetic pass, `narration.txt` — a
  single-speaker TTS generated in this build. Speech-dominant mix at the top.
- **Hype bed** (synthesized locally with ffmpeg): a low sub-bass pulse every
  0.5 s (120 BPM, 52 Hz), a pink-noise whoosh on each scene cut
  (~3.2 / 6.5 / 9.5 / 14.2 / 19.85 / 23.15 s), and a bright sting on the end card.
- Mix: narration ~0.95 gain, bed ~0.42 gain, summed — max peak −8.8 dBFS.

## How to rebuild

The film is fully deterministic (every frame is a function of timeline time).

1. Install the HyperFrames CLI (`npm install hyperframes`, v0.10.79) and provide
   a headless shell (e.g. `@sparticuz/chromium`) via `HYPERFRAMES_BROWSER_PATH`,
   plus `HYPERFRAMES_FFMPEG_PATH` / `HYPERFRAMES_FFPROBE_PATH`.
2. Build the showcase assets once:
   `./showcase_pdf.py` then `./render_pages.py` (needs the glyphpress venv + pypdfium2).
3. Render: `hyperframes render -o glyphpress_launch.mp4` (env vars as above).
4. Regenerate the narration with any TTS engine (`narration.txt` is the script;
   the Arena built-in single-voice TTS was used here) — or keep the committed
   `narration.mp3`.
5. (Optional) Synthesize the hype bed: whoosh burst per cut + 52 Hz pulse every
   0.5 s + end sting (one ffmpeg command — see repo history for the exact graph).
6. Mux: overlay narration + bed onto the rendered video with ffmpeg, re-mux at
   30 fps / 1080p (video copy + AAC audio, `-t 30`).

Rendered in this build: 1.9 MB video → **2.58 MB** after audio.
`.hyperframes/` capture artifacts are generated locally and are not committed.
