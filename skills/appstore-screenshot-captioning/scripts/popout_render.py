#!/usr/bin/env python3
"""Render App Store screenshots (iPhone 6.9", 1320x2868) from raw phone captures.

Each slide: flat solid background, a centered title and subtitle, the capture in a phone frame, and the most
persuasive pieces of the screen enlarged and lifted off the phone ("pop-outs").

Two title styles (set "title_style" in the config):
  "accent"  two-tone title: the [bracketed] keyword in the accent color, the rest in the text color.
  "tag"     the [bracketed] keyword blown up much larger than the rest, in dark text on a flat accent-colored
            tag tilted slightly; the other words sit above or below it as plain lines.
The same captions work for both, so a set can be rendered both ways and compared.

Two slide kinds (set "kind" per slide):
  "phone"   (default) the capture in a phone frame with optional pop-outs.
  "cards"   no phone: one card per feature, each with an SF Symbol icon in a round badge, a name, one line and
            optional chips. Good for "what you can do" slides. Icons come from export_symbols.swift
            (xcrun swift export_symbols.swift <symbols dir> dumbbell.fill figure.run ...).

Usage:
  python3 popout_render.py slides.json [--captures DIR] [--out DIR] [--symbols DIR] [locale ...]

  slides.json   see popout_captions.example.json next to this script
  --captures    folder with <locale>/<capture>.png (or <capture>.png shared by every locale). Default: captures/
                beside slides.json
  --out         output folder; writes <out>/<locale>/01.png ... and strip.jpg. Default: appstore/ beside slides.json
  --symbols     folder of SF Symbol PNGs for "cards" slides. Default: symbols/ beside slides.json

Needs Pillow and Apple's SF Pro fonts (https://developer.apple.com/fonts/), installed to /Library/Fonts or the
folder in "style": {"font_dir": ...}.
"""
import argparse, json, os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1320, 2868
SCREEN_W = 940          # phone screen width on the slide
BEZ = 34                # bezel + rim, from phone edge to screen

DEFAULT_STYLE = {
    "title_style": "accent",
    "background": "#1E3327",
    "text": "#EEE8DC",
    "accent": "#9CC2A6",
    "subtitle": "#B9C6BB",
    "tag_text": "#141414",
    "tag_tilt": -2.0,
    "bezel": "#0C100D",
    "rim": "#4A5E50",
    "full_battery": False,
    "card": "#17201B",
    "card_line": "#33413A",
    "badge_muted": "#2C3833",
    "font_dir": "/Library/Fonts",
}


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class Style:
    def __init__(self, raw):
        s = dict(DEFAULT_STYLE, **(raw or {}))
        self.kind = s["title_style"]
        if self.kind not in ("accent", "tag"):
            sys.exit(f'title_style must be "accent" or "tag", not {self.kind!r}')
        self.bg, self.text, self.accent = rgb(s["background"]), rgb(s["text"]), rgb(s["accent"])
        self.sub, self.tag_text = rgb(s["subtitle"]), rgb(s["tag_text"])
        self.bezel, self.rim = rgb(s["bezel"]), rgb(s["rim"])
        self.card, self.card_line, self.badge_muted = rgb(s["card"]), rgb(s["card_line"]), rgb(s["badge_muted"])
        self.tilt, self.full_battery, self.fd = float(s["tag_tilt"]), bool(s["full_battery"]), s["font_dir"]
        for name in ("Display-Heavy", "Display-Medium"):
            if not os.path.exists(f"{self.fd}/SF-Pro-{name}.otf"):
                sys.exit(f"SF Pro font not found: {self.fd}/SF-Pro-{name}.otf (install from developer.apple.com/fonts)")

    def font(self, name, size):
        return ImageFont.truetype(f"{self.fd}/SF-Pro-{name}.otf", size)


# ───────────────────────────── captions ─────────────────────────────

def runs(segment):
    """'Never Break Your [Streak]' -> [(False, 'Never Break Your'), (True, 'Streak')]"""
    out, acc = [], False
    for w in segment.split():
        start, end = "[" in w, "]" in w
        if start:
            acc = True
        word = w.replace("[", "").replace("]", "")
        if out and out[-1][0] == acc:
            out[-1] = (acc, out[-1][1] + " " + word)
        else:
            out.append((acc, word))
        if end:
            acc = False
    return out


# ───────────────────────────── title: accent style ─────────────────────────────

def title_accent(im, st, title, sub):
    d = ImageDraw.Draw(im)
    size = 118
    while True:
        f = st.font("Display-Heavy", size)
        lines = []
        for seg in title.split("|"):
            words = [(w, key) for key, text in runs(seg) for w in text.split()]
            cur = []
            for w in words:
                test = cur + [w]
                if cur and d.textlength(" ".join(x for x, _ in test), font=f) > 1180:
                    lines.append(cur)
                    cur = [w]
                else:
                    cur = test
            if cur:
                lines.append(cur)
        if (len(lines) <= 2 or size <= 70) and all(d.textlength(" ".join(x for x, _ in l), font=f) <= 1180 for l in lines):
            break
        size -= 4
    y, pitch = 190, int(size * 1.13)
    for l in lines:
        x = (W - d.textlength(" ".join(x for x, _ in l), font=f)) / 2
        for i, (w, key) in enumerate(l):
            d.text((x, y), w, font=f, fill=st.accent if key else st.text)
            x += d.textlength(w + (" " if i < len(l) - 1 else ""), font=f)
        y += pitch
    return subtitle(im, st, sub, y + 34)


# ───────────────────────────── title: tag style ─────────────────────────────

PLAIN_SIZE, TAG_SIZE = 100, 164


def title_tag(im, st, title, sub):
    """Plain words as normal lines, the [keyword] much larger on a flat tilted tag."""
    d = ImageDraw.Draw(im)
    lines = [r for seg in title.split("|") for r in runs(seg)]
    y = 150
    for is_tag, text in lines:
        if not is_tag:
            size = PLAIN_SIZE
            f = st.font("Display-Heavy", size)
            while f.getlength(text) > 1150 and size > 84:
                size -= 2
                f = st.font("Display-Heavy", size)
            rows, cur = [], ""
            for word in text.split():          # still too wide at 84 px: wrap
                test = (cur + " " + word).strip()
                if cur and f.getlength(test) > 1150:
                    rows.append(cur)
                    cur = word
                else:
                    cur = test
            rows.append(cur)
            for row in rows:
                if f.getlength(row) > 1150:
                    print(f"  warning: title text runs off the slide: {row!r}")
                d.text((W / 2, y), row, font=f, fill=st.text, anchor="ma")
                y += round(size * 1.16)
            continue
        size = TAG_SIZE
        while True:
            f = st.font("Display-Heavy", size)
            tw = f.getlength(text)
            if tw <= 1080 or size <= 72:
                break
            size -= 4
        if tw > 1080:
            print(f"  warning: tag keyword too long for the slide, shorten it: {text!r}")
        pad_x, pad_y = round(size * 0.30), round(size * 0.12)
        bw, bh = round(tw) + 2 * pad_x, round(size * 0.72) + 2 * pad_y + round(size * 0.16)
        tag = Image.new("RGBA", (bw + 40, bh + 40), (0, 0, 0, 0))
        td = ImageDraw.Draw(tag)
        td.rounded_rectangle((20, 20, 20 + bw, 20 + bh), radius=round(size * 0.16), fill=st.accent + (255,))
        td.text((20 + bw / 2, 20 + bh / 2 + round(size * 0.02)), text, font=f, fill=st.tag_text + (255,), anchor="mm")
        tag = tag.rotate(st.tilt, resample=Image.BICUBIC, expand=True)
        y += 14
        im.paste(tag, ((W - tag.width) // 2, y - (tag.height - bh) // 2), tag)
        y += bh + 44
    gap = 6 if lines and lines[-1][0] else 26
    return subtitle(im, st, sub, y + gap, size=58)   # a little smaller under the louder title


def subtitle(im, st, sub, y, size=62):
    """One line, shrunk to fit. Shorten the copy rather than let it wrap."""
    if not sub:
        return y
    d = ImageDraw.Draw(im)
    f = st.font("Display-Medium", size)
    while f.getlength(sub) > 1200 and size > 44:
        size -= 2
        f = st.font("Display-Medium", size)
    if f.getlength(sub) > 1200:
        print(f"  warning: subtitle too long for one line: {sub!r}")
    d.text((W / 2, y), sub, font=f, fill=st.sub, anchor="ma")
    return y + round(size * 1.3)


# ───────────────────────────── capture clean-up ─────────────────────────────

def full_status(shot):
    """Show the battery and signal icons full. Tuned on 1206-px-wide iPhone 16/17 Pro captures and scaled for
    others; look at the result. The empty part of each icon is moved to the filled part's color: toward the
    brightest pixel on a dark status bar, toward the darkest on a light one."""
    shot = shot.copy()
    px = shot.load()
    k = shot.width / 1206
    for x0, x1 in ((1017, 1092), (858, 926)):      # battery body, signal bars
        zone = [(x, y) for y in range(round(68 * k), round(128 * k)) for x in range(round(x0 * k), round(x1 * k) + 1)
                if x < shot.width and y < shot.height]
        if not zone:
            continue
        lum = {p: sum(px[p][:3]) / 3 for p in zone}
        lo, hi = min(lum.values()), max(lum.values())
        if hi - lo < 40:
            continue
        edge = [lum[p] for p in zone if p[0] in (zone[0][0], zone[-1][0])]
        light_bar = sum(edge) / len(edge) > 128          # background of the status bar
        white = max((px[p] for p in zone), key=lambda c: sum(c[:3]))
        dark = min((px[p] for p in zone), key=lambda c: sum(c[:3]))
        bg, ink = (white, dark) if light_bar else (dark, white)
        for p in zone:
            t = (hi - lum[p]) / (hi - lo) if light_bar else (lum[p] - lo) / (hi - lo)
            if t <= 0.06:
                continue
            t = min(1.0, t / 0.3)
            px[p] = tuple(round(bg[i] + (ink[i] - bg[i]) * t) for i in range(3))
    return shot


# ───────────────────────────── phone and pop-outs ─────────────────────────────

def phone(st, shot):
    sh = round(shot.height * SCREEN_W / shot.width)
    shot = shot.resize((SCREEN_W, sh), Image.LANCZOS)
    b = 30
    pw, ph = SCREEN_W + 2 * b, sh + 2 * b
    im = Image.new("RGBA", (pw + 8, ph + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, pw + 7, ph + 7), radius=168, fill=st.rim)
    d.rounded_rectangle((4, 4, pw + 3, ph + 3), radius=164, fill=st.bezel)
    mask = Image.new("L", shot.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, *shot.size), radius=136, fill=255)
    im.paste(shot, (b + 4, b + 4), mask)
    iw, ih, iy = round(SCREEN_W * 0.323), round(SCREEN_W * 0.096), round(SCREEN_W * 0.033)   # Dynamic Island
    ix = (pw + 8 - iw) // 2
    d.rounded_rectangle((ix, b + 4 + iy, ix + iw, b + 4 + iy + ih), radius=ih // 2, fill=(0, 0, 0))
    return im


def pop(im, st, shot, box, phone_top):
    """Lift `box` = [x0, y0, x1, y1, radius, target_width, optional y nudge] (capture pixels) out of the capture,
    enlarge it and center it over its own spot on the phone. Depth comes from a soft dark contact shadow, not glow."""
    x0, y0, x1, y1, r, tw = box[:6]
    dy = box[6] if len(box) > 6 else 0
    crop = shot.crop((x0, y0, x1, y1))
    th = round(crop.height * tw / crop.width)
    crop = crop.resize((tw, th), Image.LANCZOS)
    rr = round(r * tw / (x1 - x0))
    mask = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, tw - 1, th - 1), radius=rr, fill=255)
    cy = phone_top + BEZ + (y0 + y1) / 2 * SCREEN_W / shot.width
    px, py = (W - tw) // 2, round(cy - th / 2) + dy
    pad = 80
    sh = Image.new("L", (tw + 2 * pad, th + 2 * pad), 0)
    ImageDraw.Draw(sh).rounded_rectangle((pad, pad, pad + tw, pad + th), radius=rr, fill=120)
    sh = sh.filter(ImageFilter.GaussianBlur(30))
    im.paste((0, 0, 0), (px - pad, py - pad + 28), sh)
    im.paste(crop, (px, py), mask)
    ImageDraw.Draw(im).rounded_rectangle((px, py, px + tw - 1, py + th - 1), radius=rr, outline=st.rim, width=3)


# ───────────────────────────── icon cards ─────────────────────────────

def symbol(symbols, name, height, color):
    """An SF Symbol PNG (white on transparent) tinted `color` and scaled to `height`."""
    path = os.path.join(symbols, name + ".png")
    if not os.path.exists(path):
        sys.exit(f"Missing icon {path}. Export it: xcrun swift export_symbols.swift {symbols} {name}")
    src = Image.open(path).convert("RGBA")
    src = src.crop(src.getchannel("A").getbbox())
    w = round(src.width * height / src.height)
    out = Image.new("RGBA", (w, height), color + (0,))
    out.putalpha(src.getchannel("A").resize((w, height), Image.LANCZOS))
    return out


def chip_font(st):
    return st.font("Text-Semibold", 44) if os.path.exists(f"{st.fd}/SF-Pro-Text-Semibold.otf") else st.font("Display-Medium", 44)


def chip_rows(st, labels, width):
    f, rows, cx = chip_font(st), 1, 0
    for label in labels:
        w = round(f.getlength(label)) + 68
        if cx and cx + w > width:
            rows, cx = rows + 1, 0
        cx += w + 18
    return rows


def chips(d, st, x, y, labels, max_x):
    f = chip_font(st)
    cx, cy = x, y
    for label in labels:
        w = round(f.getlength(label)) + 68
        if cx > x and cx + w > max_x:
            cx, cy = x, cy + 104
        d.rounded_rectangle((cx, cy, cx + w, cy + 86), radius=43, outline=st.card_line, width=3)
        d.text((cx + w / 2, cy + 43), label, font=f, fill=st.text, anchor="mm")
        cx += w + 18
    return cy + 86


def fitted(st, name, text, size, width, floor):
    f = st.font(name, size)
    while f.getlength(text) > width and size > floor:
        size -= 2
        f = st.font(name, size)
    if f.getlength(text) > width:
        print(f"  warning: card text too long, shorten it: {text!r}")
    return f


def cards_slide(im, st, top, cards, symbols):
    """cards: [{"icon", "name", "line", "chips": [...], "muted": bool}] - muted cards get a quiet badge."""
    d = ImageDraw.Draw(im)
    x0, x1 = 70, W - 70
    heights = [312 + 86 + (chip_rows(st, c["chips"], x1 - 50 - (x0 + 60)) - 1) * 104 + 54 if c.get("chips") else 332
               for c in cards]
    room = H - 96 - top
    gap = max(24, min(80, (room - sum(heights)) // max(1, len(cards) - 1)))
    if sum(heights) + gap * (len(cards) - 1) > room:
        sys.exit(f"  {len(cards)} cards do not fit under this title: use fewer cards, fewer chips or a shorter title")
    y = top
    for c, h in zip(cards, heights):
        muted = c.get("muted", False)
        d.rounded_rectangle((x0, y, x1, y + h), radius=60, fill=st.card, outline=st.card_line, width=3)
        cx, cy = x0 + 160, y + 156
        d.ellipse((cx - 100, cy - 100, cx + 100, cy + 100), fill=st.badge_muted if muted else st.accent)
        glyph = symbol(symbols, c["icon"], 96, st.accent if muted else st.tag_text)
        if glyph.width > 150:
            glyph = glyph.resize((150, round(glyph.height * 150 / glyph.width)), Image.LANCZOS)
        im.paste(glyph, (cx - glyph.width // 2, cy - glyph.height // 2), glyph)
        tx = x0 + 304
        d.text((tx, y + 62), c["name"], font=fitted(st, "Display-Heavy", c["name"], 96, x1 - 50 - tx, 64), fill=st.text, anchor="la")
        line = c.get("line", "")
        d.text((tx, y + 182), line, font=fitted(st, "Display-Medium", line, 56, x1 - 50 - tx, 40), fill=st.sub, anchor="la")
        if c.get("chips"):
            chips(d, st, x0 + 60, y + 312, c["chips"], x1 - 50)
        y += h + gap


# ───────────────────────────── the set ─────────────────────────────

def find_capture(captures, locale, name):
    for p in (os.path.join(captures, locale, name + ".png"), os.path.join(captures, name + ".png")):
        if os.path.exists(p):
            return p
    return None


def render(cfg, st, captures, out, locale, symbols):
    if locale not in cfg["captions"]:
        sys.exit(f"No captions for {locale!r}; the slides file has: {', '.join(cfg['captions'])}")
    caps = [list(c) + [""] * (2 - len(c)) for c in cfg["captions"][locale]]
    os.makedirs(os.path.join(out, locale), exist_ok=True)
    for old in os.listdir(os.path.join(out, locale)):     # stale slides would otherwise be uploaded
        if old.endswith(".png") and old[:2].isdigit():
            os.remove(os.path.join(out, locale, old))
    made = []
    for i, slide in enumerate(cfg["slides"], 1):
        if i > len(caps):
            break
        title, sub = caps[i - 1][:2]
        im = Image.new("RGB", (W, H), st.bg)
        if slide.get("kind") == "cards":
            # captions may carry per-locale card text as a third item; otherwise the slide's own cards are used
            cards = caps[i - 1][2] if len(caps[i - 1]) > 2 else slide.get("cards")
            if not cards:
                sys.exit(f"Slide {i} is a cards slide with no cards: add \"cards\" to the slide or a third caption item")
            y = (title_tag if st.kind == "tag" else title_accent)(im, st, title, sub)
            cards_slide(im, st, y + 36, cards, symbols)
            dest = os.path.join(out, locale, f"{i:02d}.png")
            im.save(dest)
            made.append(im)
            print("  wrote", dest)
            continue
        path = find_capture(captures, locale, slide["capture"])
        if not path:
            print(f"  WARNING {locale}/{i:02d} skipped: no capture {slide['capture']}.png; the set has a gap")
            continue
        shot = Image.open(path).convert("RGB")
        if st.full_battery:
            shot = full_status(shot)
        y = (title_tag if st.kind == "tag" else title_accent)(im, st, title, sub)
        ph = phone(st, shot)
        top = max(y + 50, 640)
        im.paste(ph, ((W - ph.width) // 2, top), ph)
        for box in slide.get("pops", []):
            pop(im, st, shot, box, top)
        dest = os.path.join(out, locale, f"{i:02d}.png")
        im.save(dest)
        made.append(im)
        print("  wrote", dest)
    if made:
        strip = Image.new("RGB", (len(made) * 452 - 12, 956), (90, 90, 90))
        for i, im in enumerate(made):
            strip.paste(im.resize((440, 956), Image.LANCZOS), (i * 452, 0))
        strip.save(os.path.join(out, locale, "strip.jpg"), quality=88)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config")
    ap.add_argument("--captures")
    ap.add_argument("--out")
    ap.add_argument("--symbols")
    ap.add_argument("locales", nargs="*")
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(a.config))
    style = dict(cfg.get("style") or {})
    if "font_dir" in cfg:
        style.setdefault("font_dir", cfg["font_dir"])
    st = Style(style)
    captures = a.captures or os.path.join(base, "captures")
    out = a.out or os.path.join(base, "appstore")
    symbols = a.symbols or os.path.join(base, "symbols")
    icons = {c["icon"] for s in cfg["slides"] if s.get("kind") == "cards" for c in s.get("cards", [])}
    icons |= {c["icon"] for caps in cfg["captions"].values() for cap in caps if len(cap) > 2 for c in cap[2]}
    missing = sorted(n for n in icons if not os.path.exists(os.path.join(symbols, n + ".png")))
    if missing:
        sys.exit(f"Missing icons in {symbols}: export them first:\n  xcrun swift export_symbols.swift {symbols} " + " ".join(missing))
    for locale in a.locales or list(cfg["captions"]):
        print(locale)
        render(cfg, st, captures, out, locale, symbols)


if __name__ == "__main__":
    main()
