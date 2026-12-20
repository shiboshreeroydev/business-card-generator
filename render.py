"""High-resolution business-card rendering with Pillow (1050x600, 300 DPI)."""
from __future__ import annotations

import io
import os
import re

from PIL import Image, ImageDraw, ImageFont, ImageOps

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CARD_W, CARD_H = 1050, 600

THEMES = {
    "gold":   {"accent": (212, 175, 55),  "accent2": (245, 215, 120), "bg1": (8, 18, 38),  "bg2": (18, 38, 74)},
    "black":  {"accent": (200, 200, 205), "accent2": (245, 245, 248), "bg1": (10, 10, 12), "bg2": (38, 38, 44)},
    "blue":   {"accent": (59, 160, 255),  "accent2": (140, 210, 255), "bg1": (6, 20, 48),  "bg2": (12, 52, 110)},
    "purple": {"accent": (168, 110, 255), "accent2": (215, 180, 255), "bg1": (24, 10, 48), "bg2": (58, 26, 110)},
    "green":  {"accent": (52, 205, 140),  "accent2": (150, 240, 200), "bg1": (6, 34, 28),  "bg2": (12, 74, 58)},
}
LAYOUTS = ("classic", "centered", "minimal")


def hex_to_rgb(value):
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", (value or "").strip())
    if not m:
        return None
    h = m.group(1)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def resolve_theme(name, custom_color=None):
    if name == "custom":
        rgb = hex_to_rgb(custom_color)
        if rgb:
            light = tuple(min(255, c + 70) for c in rgb)
            return {"accent": rgb, "accent2": light, "bg1": (8, 18, 38), "bg2": (18, 38, 74)}
        name = "gold"
    return THEMES.get(name, THEMES["gold"])


def _font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    candidates = [
        os.path.join(BASE_DIR, "assets", "fonts", name),
        os.path.join(BASE_DIR, "static", "fonts", name),
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/" + name,
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _gradient(w, h, c1, c2):
    img = Image.new("RGB", (w, h), c1)
    px = img.load()
    for y in range(h):
        for x in range(0, w, 2):
            t = (x / w) * 0.45 + (y / h) * 0.55
            col = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))
            px[x, y] = col
            if x + 1 < w:
                px[x + 1, y] = col
    return img


def _circle_photo(path, size, accent, initials):
    """Return RGBA circle photo, or initials avatar when no/invalid photo."""
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    if path and os.path.exists(path):
        try:
            photo = Image.open(path).convert("RGB")
            photo = ImageOps.fit(photo, (size, size), Image.LANCZOS)
            mask = Image.new("L", (size, size), 0)
            ImageDraw.Draw(mask).ellipse([0, 0, size, size], fill=255)
            out.paste(photo, (0, 0), mask)
        except Exception:
            path = None
    if not path or not os.path.exists(path):
        d = ImageDraw.Draw(out)
        d.ellipse([0, 0, size, size], fill=accent + (255,))
        f = _font(int(size * 0.36), bold=True)
        d.text((size / 2, size / 2), initials, font=f, fill=(10, 18, 34), anchor="mm")
    ring = ImageDraw.Draw(out)
    ring.ellipse([3, 3, size - 4, size - 4], outline=accent + (255,), width=max(4, size // 42))
    return out


def make_vcard(data):
    lines = ["BEGIN:VCARD", "VERSION:3.0", f"FN:{data.get('name','')}"]
    if data.get("title"):
        lines.append(f"TITLE:{data['title']}")
    if data.get("company"):
        lines.append(f"ORG:{data['company']}")
    if data.get("phone"):
        lines.append(f"TEL;TYPE=CELL:{data['phone']}")
    if data.get("email"):
        lines.append(f"EMAIL:{data['email']}")
    if data.get("website"):
        site = data["website"]
        if not site.startswith(("http://", "https://")):
            site = "https://" + site
        lines.append(f"URL:{site}")
    if data.get("address"):
        lines.append(f"ADR:;;{data['address']};;;;")
    lines.append("END:VCARD")
    return "\n".join(lines)


def _qr_image(data, size):
    try:
        import qrcode
        qr = qrcode.QRCode(border=1, box_size=8)
        qr.add_data(make_vcard(data))
        qr.make(fit=True)
        return qr.make_image(fill_color=(10, 18, 34), back_color="white").convert("RGB").resize((size, size), Image.NEAREST)
    except Exception:
        img = Image.new("RGB", (size, size), "white")
        d = ImageDraw.Draw(img)
        d.rectangle([6, 6, size - 7, size - 7], outline=(10, 18, 34), width=4)
        d.text((size / 2, size / 2), "QR", font=_font(28, True), fill=(10, 18, 34), anchor="mm")
        return img


def _fit_font(draw, text, max_w, start, bold=True, minimum=18):
    size = start
    while size > minimum:
        f = _font(size, bold)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 2
    return _font(minimum, bold)


def _contact_rows(data):
    rows = []
    if data.get("phone"):
        rows.append(("\u260e", data["phone"]))
    if data.get("email"):
        rows.append(("\u2709", data["email"]))
    if data.get("website"):
        rows.append(("\u2302", data["website"].replace("https://", "").replace("http://", "")))
    if data.get("address"):
        rows.append(("\u2316", data["address"]))
    return rows[:4]


def _draw_contacts(d, rows, x, y, accent, max_w, align="left", gap=42, size=25):
    for icon, value in rows:
        f = _fit_font(d, value, max_w - 44, size, bold=False, minimum=17)
        if align == "center":
            total = 40 + d.textlength(value, font=f)
            sx = x - total / 2
        else:
            sx = x
        d.ellipse([sx, y - 15, sx + 30, y + 15], fill=accent)
        d.text((sx + 15, y), icon, font=_font(17, True), fill=(10, 18, 34), anchor="mm")
        d.text((sx + 42, y), value, font=f, fill=(235, 242, 250), anchor="lm")
        y += gap
    return y


def _socials(data):
    out = []
    for key, label in (("linkedin", "in"), ("github", "GH"), ("twitter", "X"), ("facebook", "f")):
        if data.get(key):
            out.append(label)
    return out


def _draw_socials(d, labels, x, y, accent):
    for label in labels:
        d.ellipse([x, y, x + 40, y + 40], outline=accent, width=2)
        d.text((x + 20, y + 20), label, font=_font(17, True), fill=accent, anchor="mm")
        x += 54


def render_card(data, photo_path=None, logo_path=None):
    """Render and return a PIL Image (1050x600)."""
    theme = resolve_theme(data.get("theme", "gold"), data.get("custom_color"))
    accent, accent2 = theme["accent"], theme["accent2"]
    layout = data.get("layout") if data.get("layout") in LAYOUTS else "classic"
    img = _gradient(CARD_W, CARD_H, theme["bg1"], theme["bg2"]).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    # decorative accent arcs / corner
    d.ellipse([CARD_W - 330, -260, CARD_W + 180, 250], outline=accent + (90,), width=3)
    d.ellipse([CARD_W - 260, -200, CARD_W + 130, 190], outline=accent + (55,), width=2)
    d.rectangle([0, CARD_H - 12, CARD_W, CARD_H], fill=accent)
    name = (data.get("name") or "Your Name").strip()
    initials = "".join(p[0] for p in name.split()[:2]).upper() or "?"
    rows = _contact_rows(data)
    qr = _qr_image(data, 118)

    def paste_qr(x, y):
        d.rounded_rectangle([x - 8, y - 8, x + 126, y + 126], radius=14, fill=(255, 255, 255, 255))
        img.paste(qr, (x, y))

    def paste_logo(x, y, h=54):
        if logo_path and os.path.exists(logo_path):
            try:
                logo = Image.open(logo_path).convert("RGBA")
                logo.thumbnail((190, h), Image.LANCZOS)
                img.paste(logo, (x, y), logo)
                return True
            except Exception:
                pass
        return False

    if layout == "classic":
        photo = _circle_photo(photo_path, 300, accent, initials)
        img.paste(photo, (58, 92), photo)
        d = ImageDraw.Draw(img, "RGBA")
        x = 405
        paste_logo(x, 48)
        d.text((x, 128), name, font=_fit_font(d, name, 590, 52), fill="white", anchor="lm")
        if data.get("title"):
            d.text((x, 178), data["title"], font=_fit_font(d, data["title"], 590, 30, bold=False), fill=accent2, anchor="lm")
        d.rectangle([x, 206, x + 560, 209], fill=accent)
        if data.get("company"):
            d.text((x, 238), data["company"], font=_fit_font(d, data["company"], 590, 26), fill=(210, 226, 242), anchor="lm")
        _draw_contacts(d, rows, x, 292, accent, 430)
        _draw_socials(d, _socials(data), x, 478, accent)
        paste_qr(884, 408)
        if data.get("tagline"):
            d.text((58, 452), data["tagline"][:42], font=_font(20, False), fill=(180, 205, 228), anchor="lm")

    elif layout == "centered":
        photo = _circle_photo(photo_path, 190, accent, initials)
        img.paste(photo, ((CARD_W - 190) // 2, 42), photo)
        d = ImageDraw.Draw(img, "RGBA")
        paste_logo(48, 42)
        d.text((CARD_W / 2, 272), name, font=_fit_font(d, name, 820, 50), fill="white", anchor="mm")
        if data.get("title"):
            d.text((CARD_W / 2, 318), data["title"], font=_font(28, False), fill=accent2, anchor="mm")
        d.rectangle([CARD_W / 2 - 130, 344, CARD_W / 2 + 130, 347], fill=accent)
        if data.get("company"):
            d.text((CARD_W / 2, 374), data["company"], font=_fit_font(d, data["company"], 820, 25), fill=(210, 226, 242), anchor="mm")
        _draw_contacts(d, rows[:3], CARD_W / 2 - 60, 424, accent, 640, align="center", gap=40, size=24)
        paste_qr(884, 408)

    else:  # minimal, no photo
        d.rectangle([0, 0, 26, CARD_H], fill=accent)
        paste_logo(70, 52, h=64)
        d.text((70, 178), name, font=_fit_font(d, name, 700, 58), fill="white", anchor="lm")
        if data.get("title"):
            d.text((70, 232), data["title"], font=_font(31, False), fill=accent2, anchor="lm")
        d.rectangle([70, 262, 640, 265], fill=accent)
        if data.get("company"):
            d.text((70, 296), data["company"], font=_fit_font(d, data["company"], 680, 27), fill=(210, 226, 242), anchor="lm")
        if data.get("tagline"):
            d.text((70, 336), data["tagline"][:64], font=_font(22, False), fill=(170, 200, 224), anchor="lm")
        _draw_contacts(d, rows, 70, 402, accent, 620)
        _draw_socials(d, _socials(data), 70, 512, accent)
        paste_qr(838, 330)
        d.text((897, 482), "Scan me", font=_font(20, True), fill=accent2, anchor="mm")

    return img.convert("RGB")


def save_card(data, png_path, pdf_path=None, photo_path=None, logo_path=None):
    img = render_card(data, photo_path=photo_path, logo_path=logo_path)
    os.makedirs(os.path.dirname(png_path), exist_ok=True)
    img.save(png_path, "PNG", dpi=(300, 300))
    if pdf_path:
        img.save(pdf_path, "PDF", resolution=300.0)
    return img
