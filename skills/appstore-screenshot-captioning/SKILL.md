---
name: appstore-screenshot-captioning
description: Make App Store / Google Play screenshots — from raw iPhone captures to finished, localized, keyword-rich marketing slides (flat brand-colored background, a keyword title either two-tone or blown up on a tilted tag, device frame, enlarged "3D pop-out" UI callouts, optional icon-card feature slides) and upload them via the App Store Connect API. Also overlays captions onto existing device-frame exports (AppScreens, Fastlane) with pixel-matched typography. Use whenever the user wants new or redesigned App Store screenshots, localized screenshot sets, screenshot captions, or to "make the screenshots look like the top apps".
user-invocable: true
---

# App Store Screenshots

## Workflow A: pop-out slides from raw phone captures (default for new or redesigned sets)

Engine: `scripts/popout_render.py` (copy it and a slides JSON into the project, e.g. `scripts/store-screenshots/`;
example: `scripts/popout_captions.example.json`). Upload: `scripts/asc_push.py`. Run the steps in order.

Needs Python with Pillow and Apple's SF Pro fonts (https://developer.apple.com/fonts/) in `/Library/Fonts`
(or set `"style": {"font_dir": ...}` in the slides JSON).

### 0. Ask for keywords first (captions are indexed for ASO)

Since June 2025 Apple reads screenshot caption text for search ranking, so every caption is keyword real estate.
Before writing any caption, ask the user for their keyword research per market (an export from their ASO tool, or
research it with whatever keyword tool is available). Then:
- Put the highest-traffic relevant keyword for each slide's feature in the title. Use the word people actually search,
  not the dictionary one (pt-BR "apagar" over "excluir"; es-MX "borrar" over "eliminar").
- The subtitle carries one or two secondary keywords.
- Never a keyword for a feature the app doesn't have, never a competitor brand, never "free" as a claim for a paid app.
- Never Apple trademarks (iPhone, iPad, iCloud...) in the app name, subtitle or keyword field; Apple has rejected a
  localized name for "iPhone" (citing 5.2.5). Use the local word for phone instead (celular, móvil, Handy, телефон).
  Descriptive use in captions and the description ("your iPhone") is fine.
- Make each translation read the way natives talk (rewrite, don't translate word for word) and check false friends
  (pt "borrar" = blur).

### 1. Ask the style questions (once per app)

These are taste calls the user makes; ask them together (AskUserQuestion if available) before rendering:

1. **Title style.** `accent`: the keyword in the accent color, the rest in the text color. Quiet and clean.
   `tag`: the keyword blown up much larger than the rest, dark text on a flat accent-colored tag tilted 2 degrees,
   the other words as plain lines above or below. Louder, reads at thumbnail size. If unsure, render slide 1 both
   ways and show them side by side; the same captions work for both.
2. **Status bar.** Show the battery and signal icons full (`full_battery: true`) so no slide shows a half-empty
   battery or weak signal. Works on dark and light status bars; tuned for 1206-px iPhone Pro captures, so look at
   the result on other sizes.
3. **Icon cards.** For a feature with no single good screen (a list of modes, missions, plans), a `cards` slide:
   no phone, one card per item with an SF Symbol icon in an accent-colored round badge, a name, one line and
   optional chips. Ask which slide, if any, should be one, and which icons fit (the names from Apple's SF Symbols
   app, e.g. `book.fill`, `drop.fill`). Export them with
   `xcrun swift scripts/export_symbols.swift <symbols dir> book.fill drop.fill` (macOS only); the renderer reads
   them from `--symbols` (default: `symbols/` next to the slides JSON).

Write the answers into the slides JSON (`style.title_style`, `style.full_battery`, `"kind": "cards"` slides). A
cards slide is `{"kind": "cards", "cards": [{"icon", "name", "line", "chips": [...], "muted": true|false}]}`; up to
four cards fit under a two-line title. For other languages, give the cards as a third item of that slide's caption
(`[title, subtitle, [cards...]]`), or every locale shows the slide's own cards. The example JSON has one.

### 2. Competitor research (don't guess the layout)

Pull the category leader's screenshots at full resolution and look at them next to the user's current listing:
```bash
curl -s "https://itunes.apple.com/search?term=<category>&entity=software&country=us&limit=10"   # top = highest userRatingCount
curl -s "https://itunes.apple.com/lookup?id=<id>&country=us"  # screenshotUrls; swap trailing /NNNxNNNbb.jpg for /1290x2796bb.jpg
```
Build a contact strip and name what they do (for example: solid color background, big centered title and one-line
subtitle, upright phone, UI enlarged and lifted off the phone). Copy the structure, never their colors or copy.

### 3. Color scheme

A solid, flat background (no gradients, no glow) taken from the app's own theme file, darker than or different from
the app's screen background so the phone separates. Title = the app's text color; accent = the app's primary color,
lifted if needed for 4.5:1 contrast on the background; subtitle a dimmer text color; bezel near-black with a slightly
lighter rim. For `tag` titles, `tag_text` is the dark ink that sits on the accent. Pick per app; all colors are hex
values in `style`.

### 4. Word placement

1320×2868 (iPhone 6.9"). Accent titles: SF Pro Display Heavy 118 px, centered, top at y≈190, at most 2 lines
(auto-shrinks). Tag titles: plain lines 100 px, the tag 164 px (shrinks to fit 1080 px). `|` forces a line break
(`"[Habit Tracker]|That Sticks"`). Subtitle SF Pro Display Medium 62 px (58 px in tag style), centered, one line;
shorten rather than wrap, and never leave a one- or two-word orphan line. The phone (screen 940 px wide) starts
about 50-80 px under the subtitle.

### 5. Keyword marking

Mark the keyword with brackets in the captions: `"Never Break Your [Streak]"`. The bracketed words should be the
slide's target search keyword. In `accent` style they turn the accent color; in `tag` style they go on the tag.

### 6. The 3D pop-out (what makes it not look flat)

For each phone slide, crop the 1-2 most persuasive UI elements from the capture (the biggest number, the "best"
pick, the main button, a key switch). Enlarge them about 1.3-1.45× to roughly 1150-1240 px wide so they overhang the
phone on both sides, centered over their own spot on the phone. Depth comes from a soft dark contact shadow and a
3 px rim, never glow. Boxes go in each slide's `pops` as capture-pixel coordinates
`[x0, y0, x1, y1, corner_radius, target_width, optional_y_nudge]`. Measure them by test-cropping every locale
(layouts usually match across languages). Crop tight so only the payoff pops.
- Demo numbers: if a capture shows unimpressive test data, repaint those small UI strings in the project's copy of
  the script, re-rendered from the app's own i18n strings in SF Pro Text at the measured size, weight, color and
  tracking. Keep related numbers consistent across slides (recompute totals). Never invent a capability.

### 7. Optional image-model extras

An image generation or editing tool can add a clean base, a hero illustration or a texture, as long as it stays flat
and glow-free. Don't use it for anything the deterministic Pillow path already does well, and never for UI the app
doesn't have.

### 8. Captures, render, verify, ship

- Raw captures go in `<captures>/<locale>/<name>.png` (or `<captures>/<name>.png` shared by every locale). Images
  attached in chat arrive compressed; ask for AirDropped originals (iPhone 17 = 1206×2622) for final sharpness.
- When the user sends duplicate captures, keep the one without truncated text.
- Render: `python3 popout_render.py slides.json --captures <dir> --out <dir> [--symbols <dir>] [locale ...]` clears
  old slides in `<out>/<locale>/`, then writes `01.png ...` and a `strip.jpg` contact strip. It warns when a
  capture is missing (the set then has a gap; fix it before uploading) or text is too long. Look at the strip for every locale before calling it
  done: no wrapped subtitles, no clipped tags, nothing personal in the captures (names, addresses, locations,
  notifications), status bar clean.
- Upload: `scripts/asc_push.py` (App Store Connect API key; see its header). It replaces the 6.9" iPhone set
  (`APP_IPHONE_67`) for each locale and can create locales with name, subtitle, keywords, description and What's
  New from a `metadata.json`. Creating an app-info localization auto-creates the version localization (PATCH it,
  don't POST). Don't overwrite an existing locale's name or keywords without asking; extra locales are often a
  deliberate indexing play.

## Real 3D iPhone frames (assets/devices)

Never draw or shear a phone bezel in Pillow for an angled slide; render the real iPhone 17 Pro Max model and
composite the transparent PNG:
```bash
node assets/devices/render_device.mjs --screen cap.png --out phone.png --baseRotY 180 \
  --frameColor '#cfcfd4' --rotX .. --rotY .. --rotZ .. --fov .. --distance ..
```
Then crop the output to its bounding box and composite onto the slide.

- **Browser**: Playwright with the installed Google Chrome. `playwright` must be resolvable from the skill folder,
  or set `PLAYWRIGHT_PKG` to a `node_modules` folder that has it (`CHROME_CHANNEL=''` falls back to bundled
  Chromium).
- **How the screen works**: the model's screen isn't image-mapped, so the renderer measures its front glass at
  runtime and lays the capture on its own plane with rounded corners and a Dynamic Island cutout (`--inset 0.035
  --cornerRadius 0.13` are the tuned defaults).
- **Angle conventions** (three.js YXZ order): negative `rotX` tilts the top away; positive `rotY` turns the left
  side toward the camera; positive `rotZ` leans the top left. Presets that work:
  - Hero leaning right, big: `rotX -30 rotY 35 rotZ 0 fov 34 distance 3.6`
  - Smaller phone leaning left: `rotX -28 rotY 28 rotZ -14 fov 32 distance 4.0`
  - Front-facing: `rotX 0 rotY 0 rotZ 0 fov 22 distance 6.2`
- **zsh gotcha**: don't batch presets with `set -- "a b c"`; zsh doesn't word-split it. Drive batches from Python.
- **Flat alternative**: Apple's official Product Bezels (developer.apple.com/design/resources).
- **Attribution**: the model is CC BY 4.0 by Ranguel (`assets/devices/CREDITS.md`). Credit Ranguel in the shipping
  app's credits whenever a render of it goes out.

---

# Workflow B: captioning existing device-frame exports

Add caption text to blank screenshot exports that already have a device frame (from AppScreens, Fastlane and
similar). Deterministic Pillow, so it's cheap and repeatable.

1. **Get two exports from the screenshot tool**: "With Captions" for one reference locale (your style reference:
   font, size, color, position; measure it, never guess) and "No Captions" for every locale. Export per size
   (iPhone 6.9" = 1320×2868, iPad 13" = 2064×2752).
2. **Measure the reference** (below): accent hex, title and subtitle sizes, y-positions.
3. **Render** each slide with `python3 scripts/caption.py spec.json`, where `spec.json` is
   `{"base_path": "blank/01.png", "out_path": "out/01.png", "words": [["Deep", [153,153,244]], ["Sleep", [153,153,244]],
   ["Sounds", [255,255,255]]], "subtitle": "...", "title_size": 116, "sub_size": 54, "center_y": 400}`. Each title
   word carries its own color, so the keyword words get the accent and the rest white. SF Pro Display Heavy title
   (wraps to 2 lines, block centered on `center_y`), SF Pro Display Medium subtitle.
4. Save each locale to its own folder and re-import into the tool, or upload with `asc_push.py`.

For a photo hero or a labeled-figure slide, write a small per-app script in the project that imports
`caption.render()`; keep chip and label text to researched native keywords, and drop star ratings or review quotes in
localized markets (they read as fabricated).

## Calibrating to a reference (do this, don't eyeball)

```python
from PIL import Image
im = Image.open(REF).convert("RGB"); W, H = im.size; px = im.load()
# accent hex: scan the keyword region for the most saturated pixel cluster
# title/subtitle y-extent: rows where count(sum(px) > 430) exceeds a threshold
# font px: measure the cap height of a title glyph; size ≈ cap_height / 0.7
```

## Gotchas
- Colors from JSON arrive as lists: `tuple(c)` before Pillow, or it raises "color must be int or tuple".
- Diacritics: SF Pro covers Polish and Czech (ł ż ę č ř ě ů); verify by rendering.
- Localized feature names: take them from the app's own i18n files, don't translate yourself.
- macOS `._` files appear after copies to exFAT drives: `find OUT -name '._*' -delete`.
- Numeric keywords (e.g. "528 Hz", "8 hours") work across languages with no translation.
- iPhone 6.9" = 1320×2868, 6.5" = 1284×2778, iPad 13" = 2064×2752 (portrait, RGB, no alpha). iPad is 4:3 and needs
  its own art.

## Scripts
- `scripts/popout_render.py`: Workflow A renderer (accent or tag titles, phone and cards slides, pop-outs, full
  status bar, contact strip).
- `scripts/popout_captions.example.json`: a complete slides file for a made-up app, in two locales.
- `scripts/export_symbols.swift`: exports SF Symbols as PNGs for `cards` slides (macOS).
- `scripts/asc_push.py`: uploads screenshots and localized metadata to App Store Connect.
- `scripts/caption.py`: Workflow B caption engine (two-tone title and subtitle).
