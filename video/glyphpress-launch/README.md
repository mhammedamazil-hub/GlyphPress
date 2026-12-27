# GlyphPress — launch video

A ~60-second launch film for GlyphPress (1920x1080, 30 fps, H.264 MP4),
rendered with [HyperFrames](https://github.com/heygen-com/hyperframes) from a
single HTML composition. The showcase PDF inside the film is a real GlyphPress
document built with the tool itself (see `showcase_pdf.py`).

## Files

| File | What it is |
|---|---|
| `index.html` | The whole film: one root composition, 7 scenes (hook / tension / reveal / proof / payoff / claim / end card) |
| `SPEC.md` | Director's brief: palette, type, motion, shots, QA frames |
| `assets/page1.png` | Cover page of the showcase PDF (real output) |
| `assets/page2.png` | Data page of the showcase PDF (real output) |
| `assets/showcase.pdf` | The GlyphPress-built document shown in the film |
| `assets/*.ttf` | Bundled fonts (OFL) used by the composition |
| `vendor/gsap.min.js` | GSAP 3.15.0 (vendored offline; no CDN fetch) |
| `showcase_pdf.py` | Builds the showcase PDF (needs the glyphpress venv) |
| `render_pages.py` | Renders its pages to PNG with pypdfium2 |
| `glyphpress_launch.mp4` | The rendered video (5.2 MB, 60.0 s, 1800 frames) |

## Scenes

| # | Window | Beat |
|---|---|---|
| 1 | 0–5 s | Hook: the finished output, first |
| 2 | 5–12 s | Tension: three pains struck out |
| 3 | 12–17 s | Reveal: Meet GlyphPress |
| 4 | 17–38 s | Proof: `pip install` + the real README example |
| 5 | 38–50 s | Payoff: the data page, with its headline |
| 6 | 50–55 s | Claim: "Generate, inspect and edit — in Python" |
| 7 | 55–60 s | End card: wordmark + install command + URLs |

## How to rebuild

The film is fully deterministic (every frame is a function of timeline time),
but the toolchain lives outside the repo on purpose (see below).

1. Install the HyperFrames CLI into a scratch project:
   `npm install hyperframes` (CLI v0.10.79).
2. Provide a Chrome headless shell. In this build it came from
   `@sparticuz/chromium` (chromium.br -> /tmp/chromium_bin/chrome-headless-shell,
   plus its `lib/` folder of runtime libs) so no external download is needed:
   set `HYPERFRAMES_BROWSER_PATH` to the binary and export
   `LD_LIBRARY_PATH` to the lib folder.
3. Provide ffmpeg/ffprobe: `@ffmpeg-installer/ffmpeg` + `@ffprobe-installer/ffprobe`
   under the scratch project; set `HYPERFRAMES_FFMPEG_PATH` and
   `HYPERFRAMES_FFPROBE_PATH` to the two binaries.
4. Build the showcase assets once:
   `/tmp/video_venv/bin/python showcase_pdf.py` then `render_pages.py`
   (the venv holds the editable GlyphPress install + pypdfium2).
5. Render:
   `hyperframes render -o glyphpress_launch.mp4`

This folder is committed with the repo: the film, its sources, its build notes
and the real showcase assets. The HyperFrames capture artifacts (`.hyperframes/`,
snapshot PNGs) are generated locally and intentionally not committed.
