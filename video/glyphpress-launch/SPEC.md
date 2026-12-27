# SPEC — GlyphPress launch film (30 s)

**GOAL:** the viewer remembers one thing — a complete, designed PDF in plain Python, editable after the fact — in under 30 seconds, with energy.
**OUTPUT:** HyperFrames (HTML → MP4), 1920×1080, 30 fps, 30 s = 900 frames.
**TIME:** 30 s. Tone: urgent, fast-cut, punchy — no long holds, no idle frames.

LOOK
- Ground: #141416 (ink) full-bleed, one vignette (6%), one faint grid (repeating-linear-gradient, 2% white) — the ground stays one world across the film.
- Ink: #f4f1ea (warm paper-white). Muted: #98938b. Accent: #ff5a36 (noir orange) — one highlighted word per shot, max.
- Type: display Fraunces Black 88–172 px, tracking -2%; headline Space Grotesk Bold 44–88 px; body Inter 26–30 px; code JetBrains Mono 26–30 px; labels Space Grotesk 22 px uppercase tracked +42%.
- The showcase page is the one "paper" object in the film: flat, 1 px warm-white edge, 30 px contact shadow, never tilted in 3D.
- Accent appears ONLY on: the hook headline word “Python”/“hand-drawn”, the reveal mark (orange Press), the claim em “in Python”, the end card command/dot, and strikes.

OBJECTS
- A "page" object (the real showcase PDF page — page1.png / page2.png, built by GlyphPress, not invented).
- A "code" object: terminal pane (#1d1d21) with orange-dot chrome, the typed `pip install glyphpress` plus the real README-style Document example.
- A typographic mark: the wordmark "GlyphPress" — no invented logo.

MOTION
- Every scene is quick: entrances 0.35–0.7 s with power3/expo eases, hard out-fade 0.35 s; no scene holds static beyond ~1.2 s.
- Pages: expo.out rise from y+scale, never rotate.
- Code typing: per-character stagger 0.075 s; code lines stagger 0.22 s.
- Strike-throughs: scaleX 0→1 from-left, 0.22 s.
- Hype sound choreography: thump pulse every 0.5 s (120 BPM) under everything, whoosh burst on each scene cut, a bright sting at the end card — synthesized locally with ffmpeg.

SHOTS
1. Hook 0–3.5 s (0..105): cover page + "Reports used to be / hand-drawn." — hard open, fades at 3.1.
2. Tension 3.5–6.75 s (105..203): three pains strike through one at a time (stagger 0.65 s, strike 0.22 s).
3. Reveal 6.75–9.75 s (203..293): "Meet" eyebrow + "GlyphPress" mark pops back.out(2.2), underline, badge.
4. Proof 9.75–14.5 s (293..435): typed `pip install glyphpress` (22 chars, 0.075 s stagger), then 5-line real example.
5. Payoff 14.5–20 s (435..600): data page rises expo.out + "Charts, KPIs, tables that break."
6. Claim 20–23.5 s (600..705): "Generate, inspect and edit — in Python." + underline pop.
7. End card 23.5–30 s (705..900): wordmark + install command + URLs, held through the last frame.

BANNED
- dark void with floating chips; glow/bloom/neon; purple-blue gradients; glass cards; everything fading up at once; corner HUD labels or frame borders; fake logins/brand logos; 3D tilts on product UI; invented mini-dashboards.

QA (30 s budget)
- Frames 1 (0.5 s), 3 (6.0 s, tension mid-strike), 5 (13.2 s, code typed), 7 (29 s, end card) must render correctly, and no frame may show a clip bleeding or a half-staggered element.
