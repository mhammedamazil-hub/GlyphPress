# SPEC — GlyphPress launch film

**GOAL:** the viewer remembers one thing — a complete, designed PDF in plain Python, editable after the fact.
**OUTPUT:** HyperFrames (HTML → MP4), 1920×1080, 30 fps, 60 s = 1800 frames.
**TIME:** 60 s. Tone: confident, quiet, typography-led — no glow, no particles, no 3D tilts.

LOOK
- Ground: #141416 (ink) full-bleed, one vignette (6%), one faint grid (repeating-linear-gradient, 2% white) — the ground stays one world across the film.
- Ink: #f4f1ea (warm paper-white). Muted: #98938b. Accent: #ff5a36 (noir orange) — one highlighted word per shot, max.
- Type: display Fraunces Black 120–170 px, tracking -2%; headline Space Grotesk Bold 64–88 px; body Inter 30–36 px; code JetBrains Mono 26–30 px; labels Space Grotesk 24 px uppercase tracked +4%.
- The showcase page is the one "paper" object in the film: flat, 1 px warm-white edge, 36 px contact shadow at 45°, scale 1.0–1.06, never tilted in 3D.
- Accent appears ONLY on: the hook headline word “python”, the reveal underline, the claim punctuation, the end card command, the ¶ mark.

OBJECTS
- A "page" object (the real showcase PDF page, page1.png / page2.png — built by GlyphPress, not invented) — scale, y-settle.
- A "code" object: 72%-width terminal/editor pane (#1c1c1f) with a 3px-rounded orange-dot chrome strip, real GLYPHPRESS README example typed in as characters.
- A typographic mark: the wordmark "GlyphPress" with ¶ accent — no invented logo.

MOTION
- Enters: power3.out, 0.45 s, y=36→0, opacity 0→1. Exits: fade 0.25 s.
- Pages: scale 1.12→1.0 + y + opacity, ease expo.out 0.6 s.
- Code typing: per-character stagger 0.022 s, opacity 0→1.
- Strike-throughs: scaleX 0→1 from-left, linear 0.22 s, delay per stagger.
- Push-in on page: 0→1 across the whole scene (duration = scene length), scale 1→1.035, ease none (it must hold still when a frame is grabbed).

SHOTS
1. Hook 0–5 s (frame 0..150): cover page (page1.png) settles in from scale 1.1, headline "A finished report, *written in Python*." (accent on “Python”) — holds.
2. Tension 5–12 s (150..360): three pain-lines strike through one at a time on the four-line scan; the page holds behind as ground. Line: none.
   - "Hand-place every line." → strike
   - "Re-wrap every page by hand." → strike
   - "Redraw the file to edit the page." → strike
3. Reveal 12–17 s (360..510): ¶ + "Meet GlyphPress" — display scale-in, underline draws (scaleX 0→1, linear 0.4 s).
4. Proof 17–38 s (510..1140): code pane with `pip install glyphpress`, typed line-by-line, then the README-style Document example — all real copy, no invented output.
5. Payoff 38–50 s (1140..1500): the data page (page2.png, KPI cards + bar chart + table) rises from below center, big; headline: "Charts, KPI cards, tables that break." Accent on the words “break”.
6. Claim 50–55 s (1500..1650): "Generate, inspect and edit — in Python." One line, no page.
7. End card 55–60 s (1650..1800): ¶ + wordmark + "pip install glyphpress" + URLs, hold through the last frame.

BANNED
- dark void with floating chips; glow/bloom/neon; purple-blue gradients; glass cards; everything fading up at once; corner HUD labels or frame borders; fake logins/brand logos; 3D tilts on product UI; invented mini-dashboards.

QA
- frame 0: page + hook line visible, not black
- frame 150: hook still settled, scene 2 about to start
- frame 360: three pains struck, clean edges
- frame 465: ¶ + wordmark centered, underline drawn
- frame 1100: code fully typed
- frame 1330: data page centered, headline accent
- frame 1770: end card settled, URLs visible
