"""Generate stylised studio product photos for the demo catalogue.

Run from the project root:  .venv/bin/python tools/make_images.py
Images are written to media/products/<slug>.jpg and intentionally contain no
text, so they look like clean e-commerce product shots.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "media" / "products"
OUT.mkdir(parents=True, exist_ok=True)

SIZE = 1200
SS = 2  # supersampling for smooth edges

PAPER_TOP = (247, 244, 238)
PAPER_BOTTOM = (228, 221, 210)
INK = (24, 24, 24)


def canvas():
    img = Image.new("RGB", (SIZE * SS, SIZE * SS), PAPER_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(SIZE * SS):
        t = y / (SIZE * SS)
        color = tuple(
            int(PAPER_TOP[i] * (1 - t) + PAPER_BOTTOM[i] * t) for i in range(3)
        )
        draw.line([(0, y), (SIZE * SS, y)], fill=color)

    # soft vignette / studio light
    glow = Image.new("L", (SIZE * SS, SIZE * SS), 0)
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse(
        (SIZE * SS * 0.12, SIZE * SS * 0.04, SIZE * SS * 0.88, SIZE * SS * 0.72),
        fill=110,
    )
    glow = glow.filter(ImageFilter.GaussianBlur(120 * SS))
    white = Image.new("RGB", img.size, (255, 255, 255))
    img = Image.composite(white, img, glow.point(lambda v: int(v * 0.45)))
    return img


def shadow(img, box, radius, blur=40, opacity=70, offset=(0, 40)):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    x0, y0, x1, y1 = [v * SS for v in box]
    dx, dy = offset[0] * SS, offset[1] * SS
    draw.rounded_rectangle(
        (x0 + dx, y0 + dy, x1 + dx, y1 + dy),
        radius=radius * SS,
        fill=(20, 18, 15, opacity),
    )
    layer = layer.filter(ImageFilter.GaussianBlur(blur * SS))
    img.alpha_composite(layer)
    return img


def gradient(box, top, bottom):
    w = max(1, box[2] - box[0])
    h = max(1, box[3] - box[1])
    grad = Image.new("RGBA", (w, h))
    draw = ImageDraw.Draw(grad)
    for y in range(h):
        t = y / max(h - 1, 1)
        color = tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
        draw.line([(0, y), (w, y)], fill=color + (255,))
    return grad


def rounded(img, box, radius, top, bottom, outline=None, width=0):
    box = [v * SS for v in box]
    radius *= SS
    w, h = box[2] - box[0], box[3] - box[1]
    shape = Image.new("L", (w, h), 0)
    ImageDraw.Draw(shape).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    fill = gradient((0, 0, w, h), top, bottom)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.paste(fill, (0, 0), shape)
    if outline:
        border = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(border).rounded_rectangle(
            (0, 0, w - 1, h - 1),
            radius=radius,
            outline=outline + (255,),
            width=max(1, width * SS),
        )
        layer.alpha_composite(border)
    img.alpha_composite(layer, (int(box[0]), int(box[1])))
    return img


def circle(img, center, radius, color, blur=0):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cx, cy = center[0] * SS, center[1] * SS
    r = radius * SS
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color + (255,))
    if blur:
        layer = layer.filter(ImageFilter.GaussianBlur(blur * SS))
    img.alpha_composite(layer)
    return img


def line(img, points, fill, width):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    draw.line([(p[0] * SS, p[1] * SS) for p in points], fill=fill + (255,), width=width * SS)
    img.alpha_composite(layer)
    return img


def wallpaper(img, box, colors, radius):
    """Abstract gradient wallpaper inside a rounded screen mask."""
    x0, y0, x1, y1 = [v * SS for v in box]
    w, h = int(x1 - x0), int(y1 - y0)
    screen = gradient((0, 0, w, h), colors[0], colors[1])
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.alpha_composite(screen)
    draw = ImageDraw.Draw(layer)
    for i, (cx, cy, r, color) in enumerate(colors[2]):
        draw.ellipse(
            (
                int(cx * w - r * w),
                int(cy * h - r * w),
                int(cx * w + r * w),
                int(cy * h + r * w),
            ),
            fill=color,
        )
    layer = layer.filter(ImageFilter.GaussianBlur(18 * SS))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius * SS, fill=255)
    img.paste(layer, (int(x0), int(y0)), mask)
    return img


def phone(img, titanium=False, accent=(28, 30, 38)):
    body_top = (198, 196, 190) if titanium else (58, 60, 66)
    body_bottom = (150, 148, 143) if titanium else (20, 21, 25)
    box = (420, 190, 780, 1010)
    img = shadow(img, box, 68, blur=46, opacity=85, offset=(0, 34))
    img = rounded(img, box, 68, body_top, body_bottom, outline=(245, 242, 236), width=3)
    img = rounded(img, (437, 208, 763, 992), 54, (16, 16, 18), (9, 9, 11))
    img = wallpaper(
        img,
        (452, 223, 748, 977),
        [
            (30, 44, 86) if not titanium else (74, 63, 58),
            (8, 10, 22) if not titanium else (35, 31, 30),
            [
                (0.72, 0.18, 0.36, (60, 120, 240, 200)),
                (0.24, 0.62, 0.42, (140, 70, 220, 150)),
                (0.58, 0.82, 0.32, (255, 140, 90, 120)),
            ],
        ],
        44,
    )
    # punch-hole camera
    img = circle(img, (600, 250), 9, (5, 5, 7))
    # side buttons
    img = rounded(img, (410, 430, 421, 520), 5, (120, 120, 124), (80, 80, 84))
    img = rounded(img, (410, 550, 421, 640), 5, (120, 120, 124), (80, 80, 84))
    img = rounded(img, (779, 470, 790, 610), 5, (120, 120, 124), (80, 80, 84))
    # glare
    glare = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(glare).polygon(
        [
            (490 * SS, 225 * SS),
            (560 * SS, 225 * SS),
            (500 * SS, 975 * SS),
            (455 * SS, 975 * SS),
        ],
        fill=(255, 255, 255, 24),
    )
    glare = glare.filter(ImageFilter.GaussianBlur(12 * SS))
    img.alpha_composite(glare)
    return img


def laptop(img, dark=True):
    body_top = (56, 58, 64) if dark else (206, 204, 198)
    body_bottom = (27, 28, 32) if dark else (160, 158, 152)
    img = shadow(img, (300, 330, 900, 780), 26, blur=40, opacity=80, offset=(0, 46))
    img = rounded(img, (300, 330, 900, 760), 24, body_top, body_bottom, outline=(235, 232, 226), width=3)
    img = rounded(img, (316, 346, 884, 738), 14, (10, 10, 12), (5, 5, 6))
    img = wallpaper(
        img,
        (328, 358, 872, 726),
        [
            (18, 26, 50),
            (5, 6, 12),
            [
                (0.25, 0.32, 0.36, (56, 108, 220, 170)),
                (0.74, 0.62, 0.42, (104, 62, 190, 120)),
                (0.55, 0.16, 0.2, (44, 150, 160, 90)),
            ],
        ],
        8,
    )
    # base
    img = shadow(img, (258, 760, 942, 836), 20, blur=26, opacity=90, offset=(0, 18))
    img = rounded(img, (258, 756, 942, 826), 16, (174, 174, 178), (104, 104, 110))
    img = rounded(img, (258, 756, 942, 776), 12, (206, 206, 208), (150, 150, 154))
    # notch / trackpad hint
    img = rounded(img, (548, 770, 652, 778), 4, (120, 120, 124), (90, 90, 94))
    return img


def headphones(img, color=(38, 40, 46)):
    img = shadow(img, (320, 270, 880, 880), 330, blur=52, opacity=75, offset=(0, 40))
    # headband
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    draw.arc(
        (360 * SS, 220 * SS, 840 * SS, 740 * SS),
        start=190,
        end=350,
        fill=color + (255,),
        width=54 * SS,
    )
    draw.arc(
        (382 * SS, 240 * SS, 818 * SS, 700 * SS),
        start=194,
        end=346,
        fill=(92, 94, 100, 255),
        width=10 * SS,
    )
    layer = layer.filter(ImageFilter.GaussianBlur(1 * SS))
    img.alpha_composite(layer)
    # earcups
    for cx in (360, 840):
        img = shadow(img, (cx - 105, 530, cx + 105, 870), 92, blur=26, opacity=90, offset=(0, 20))
        img = rounded(
            img,
            (cx - 100, 530, cx + 100, 870),
            88,
            (72, 74, 80),
            (24, 25, 30),
            outline=(120, 122, 128),
            width=2,
        )
        img = rounded(img, (cx - 62, 590, cx + 62, 815), 58, (26, 27, 32), (12, 13, 16))
        img = circle(img, (cx, 700), 18, (70, 72, 78))
        img = circle(img, (cx, 700), 8, (110, 112, 118))
    # hinges
    img = rounded(img, (326, 505, 394, 570), 22, (110, 112, 118), (55, 56, 62))
    img = rounded(img, (806, 505, 874, 570), 22, (110, 112, 118), (55, 56, 62))
    return img


def earbuds(img):
    img = shadow(img, (370, 380, 830, 820), 150, blur=40, opacity=70, offset=(0, 30))
    # case
    img = rounded(img, (370, 430, 830, 840), 140, (242, 242, 240), (196, 196, 192), outline=(220, 220, 216), width=2)
    img = rounded(img, (390, 450, 810, 800), 120, (250, 250, 248), (218, 218, 214))
    # lid seam
    img = line(img, [(394, 580), (806, 580)], (198, 198, 194), 4)
    img = circle(img, (600, 660), 6, (110, 110, 110))
    # buds
    for cx, flip in [(510, 1), (690, -1)]:
        img = shadow(img, (cx - 52, 300, cx + 52, 520), 60, blur=18, opacity=50, offset=(0, 14))
        img = circle(img, (cx, 358), 48, (248, 248, 246))
        img = rounded(img, (cx - 24, 380, cx + 24, 508), 24, (250, 250, 248), (214, 214, 210))
        img = rounded(img, (cx - 12, 462, cx + 12, 536), 12, (232, 232, 228), (184, 184, 180))
        img = circle(img, (cx, 358), 12, (206, 206, 202))
    return img


def watch(img, apple=True):
    body = (44, 46, 52) if apple else (60, 62, 70)
    img = shadow(img, (470, 160, 730, 1030), 120, blur=44, opacity=70, offset=(0, 28))
    # bands
    img = rounded(img, (487, 170, 713, 560), 90, (64, 66, 72), (30, 31, 36))
    img = rounded(img, (487, 640, 713, 1030), 90, (64, 66, 72), (30, 31, 36))
    # case
    img = rounded(img, (430, 360, 770, 800), 108, (94, 96, 102), body, outline=(150, 152, 158), width=3)
    img = rounded(img, (454, 386, 746, 774), 88, (10, 10, 12), (5, 5, 6))
    img = wallpaper(
        img,
        (468, 400, 732, 760),
        [
            (20, 26, 50),
            (6, 7, 14),
            [
                (0.28, 0.36, 0.4, (255, 90, 60, 190)),
                (0.72, 0.3, 0.34, (30, 180, 240, 160)),
                (0.5, 0.78, 0.45, (120, 60, 220, 120)),
            ],
        ],
        80,
    )
    # time text-ish marks
    for i, w in enumerate([90, 140, 70]):
        y = 520 + i * 55
        img = rounded(img, (560, y, 560 + w, y + 12), 6, (255, 255, 255), (235, 235, 235))
    # crown
    img = rounded(img, (766, 500, 796, 570), 12, (140, 142, 148), (80, 82, 88))
    img = rounded(img, (766, 590, 792, 640), 10, (120, 122, 128), (70, 72, 78))
    return img


def console(img):
    img = shadow(img, (420, 170, 800, 1010), 40, blur=48, opacity=75, offset=(0, 36))
    # white side panels
    img = rounded(img, (420, 200, 570, 1000), 60, (248, 248, 246), (206, 206, 204), outline=(230, 230, 228), width=2)
    img = rounded(img, (650, 200, 800, 1000), 60, (248, 248, 246), (206, 206, 204), outline=(230, 230, 228), width=2)
    # black core
    img = rounded(img, (530, 240, 690, 960), 44, (34, 35, 40), (12, 12, 16))
    img = rounded(img, (530, 240, 690, 330), 40, (52, 54, 62), (28, 29, 34))
    # blue light
    img = rounded(img, (548, 360, 560, 900), 6, (130, 210, 255), (40, 110, 220))
    img = rounded(img, (660, 360, 672, 900), 6, (40, 110, 220), (20, 60, 150))
    # disc slot
    img = line(img, [(568, 760), (652, 760)], (8, 9, 12), 7)
    # stand
    img = rounded(img, (455, 995, 765, 1030), 14, (210, 210, 208), (160, 160, 158))
    return img


def camera(img):
    img = shadow(img, (300, 400, 900, 850), 40, blur=44, opacity=80, offset=(0, 34))
    img = rounded(img, (300, 410, 900, 840), 34, (54, 56, 62), (28, 29, 34), outline=(95, 97, 103), width=3)
    img = rounded(img, (300, 410, 900, 520), 26, (74, 76, 82), (44, 45, 50))
    # grip
    img = rounded(img, (740, 500, 900, 840), 30, (46, 48, 54), (24, 25, 30))
    # lens
    img = circle(img, (520, 634), 150, (20, 21, 25))
    img = circle(img, (520, 634), 128, (38, 40, 46))
    img = circle(img, (520, 634), 96, (12, 13, 16))
    img = circle(img, (520, 634), 72, (34, 58, 96))
    img = circle(img, (500, 610), 26, (120, 160, 220))
    img = circle(img, (548, 660), 10, (210, 230, 255))
    # flash and dials
    img = rounded(img, (650, 470, 720, 520), 10, (220, 220, 215), (160, 160, 155))
    img = circle(img, (790, 470), 30, (70, 72, 78))
    img = rounded(img, (360, 440, 470, 500), 12, (90, 92, 98), (50, 51, 56))
    img = circle(img, (420, 470), 8, (30, 30, 34))
    # hotshoe
    img = rounded(img, (540, 380, 660, 415), 6, (90, 92, 98), (50, 51, 56))
    return img


def speaker(img):
    img = shadow(img, (410, 280, 790, 940), 180, blur=48, opacity=75, offset=(0, 36))
    img = rounded(img, (410, 300, 790, 940), 175, (56, 58, 64), (24, 25, 30), outline=(100, 102, 108), width=3)
    img = rounded(img, (430, 330, 770, 900), 160, (40, 42, 48), (16, 17, 21))
    # mesh dots
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for row in range(20):
        for col in range(11):
            x = 470 + col * 27
            y = 380 + row * 25
            if (col - 5) ** 2 / 30 + (row - 9.5) ** 2 / 80 < 1:
                draw.ellipse(
                    (x * SS, y * SS, (x + 4) * SS, (y + 4) * SS),
                    fill=(90, 92, 98, 180),
                )
    img.alpha_composite(layer)
    # caps / logo bar
    img = rounded(img, (450, 320, 750, 370), 24, (72, 74, 80), (44, 45, 50))
    img = rounded(img, (500, 910, 700, 935), 12, (20, 20, 24), (10, 10, 12))
    return img


def tablet(img):
    img = shadow(img, (360, 220, 810, 980), 60, blur=46, opacity=80, offset=(0, 32))
    img = rounded(img, (360, 220, 810, 980), 58, (198, 196, 190), (150, 148, 143), outline=(230, 228, 222), width=3)
    img = rounded(img, (378, 238, 792, 962), 44, (10, 10, 12), (5, 5, 6))
    img = wallpaper(
        img,
        (392, 252, 778, 948),
        [
            (30, 42, 80),
            (8, 9, 20),
            [
                (0.3, 0.26, 0.4, (255, 120, 60, 190)),
                (0.7, 0.66, 0.46, (50, 140, 240, 150)),
                (0.48, 0.85, 0.3, (160, 60, 220, 120)),
            ],
        ],
        34,
    )
    img = circle(img, (585, 250), 6, (8, 8, 10))
    # pencil
    img = shadow(img, (820, 300, 862, 830), 18, blur=16, opacity=60, offset=(0, 10))
    img = rounded(img, (820, 300, 862, 830), 18, (244, 244, 242), (206, 206, 202))
    img = rounded(img, (820, 790, 862, 860), 14, (210, 210, 206), (170, 170, 166))
    img = rounded(img, (820, 300, 862, 330), 12, (230, 230, 226), (200, 200, 196))
    return img


def monitor(img):
    img = shadow(img, (250, 280, 950, 760), 24, blur=44, opacity=75, offset=(0, 36))
    img = rounded(img, (250, 280, 950, 760), 22, (50, 52, 58), (22, 23, 28), outline=(90, 92, 98), width=3)
    img = rounded(img, (266, 296, 934, 736), 12, (8, 8, 10), (4, 4, 5))
    img = wallpaper(
        img,
        (278, 308, 922, 724),
        [
            (18, 24, 48),
            (5, 6, 12),
            [
                (0.2, 0.24, 0.38, (230, 70, 90, 190)),
                (0.75, 0.22, 0.32, (60, 120, 255, 170)),
                (0.5, 0.75, 0.4, (120, 50, 220, 130)),
            ],
        ],
        6,
    )
    # stand
    img = rounded(img, (560, 760, 640, 920), 10, (70, 72, 78), (40, 41, 46))
    img = rounded(img, (450, 900, 750, 950), 18, (84, 86, 92), (48, 49, 54))
    img = rounded(img, (450, 900, 750, 925), 12, (110, 112, 118), (70, 72, 78))
    return img


def mouse(img):
    img = shadow(img, (420, 280, 780, 930), 160, blur=42, opacity=70, offset=(0, 30))
    img = rounded(img, (420, 300, 780, 930), 160, (70, 72, 78), (30, 31, 36), outline=(110, 112, 118), width=3)
    img = rounded(img, (445, 325, 755, 905), 140, (48, 50, 56), (20, 21, 25))
    img = line(img, [(600, 350), (600, 560)], (90, 92, 98), 4)
    img = rounded(img, (575, 400, 625, 500), 24, (120, 122, 128), (70, 72, 78))
    # thumb rest
    img = rounded(img, (430, 560, 500, 760), 40, (58, 60, 66), (34, 35, 40))
    # side buttons
    img = rounded(img, (430, 520, 446, 590), 6, (100, 102, 108), (60, 61, 66))
    img = rounded(img, (430, 610, 446, 680), 6, (100, 102, 108), (60, 61, 66))
    return img


def powerbank(img):
    img = shadow(img, (430, 280, 770, 940), 40, blur=42, opacity=70, offset=(0, 30))
    img = rounded(img, (430, 300, 770, 920), 40, (58, 60, 66), (24, 25, 30), outline=(100, 102, 108), width=3)
    img = rounded(img, (450, 320, 750, 900), 30, (38, 40, 46), (16, 17, 21))
    # LED dots
    for i in range(4):
        img = circle(img, (510 + i * 60, 760), 12, (90, 220, 160) if i < 3 else (70, 72, 78))
    # USB ports
    img = rounded(img, (480, 840, 560, 862), 6, (12, 12, 14), (6, 6, 8))
    img = rounded(img, (590, 840, 670, 862), 6, (12, 12, 14), (6, 6, 8))
    # accent line
    img = rounded(img, (490, 360, 710, 372), 6, (90, 220, 160), (40, 140, 100))
    return img


def render(kind):
    img = canvas().convert("RGBA")
    if kind == "phone":
        img = phone(img)
    elif kind == "phone-titanium":
        img = phone(img, titanium=True)
    elif kind == "laptop":
        img = laptop(img)
    elif kind == "laptop-dark":
        img = laptop(img, dark=False)
    elif kind == "headphones":
        img = headphones(img)
    elif kind == "earbuds":
        img = earbuds(img)
    elif kind == "watch-apple":
        img = watch(img, apple=True)
    elif kind == "watch-samsung":
        img = watch(img, apple=False)
    elif kind == "console":
        img = console(img)
    elif kind == "camera":
        img = camera(img)
    elif kind == "speaker":
        img = speaker(img)
    elif kind == "tablet":
        img = tablet(img)
    elif kind == "monitor":
        img = monitor(img)
    elif kind == "mouse":
        img = mouse(img)
    elif kind == "powerbank":
        img = powerbank(img)
    else:
        raise ValueError(kind)

    img = img.convert("RGB").resize((SIZE, SIZE), Image.LANCZOS)
    return img


PRODUCTS = {
    "samsung-galaxy-s25-ultra": "phone",
    "apple-iphone-17-pro": "phone-titanium",
    "apple-macbook-air-m4": "laptop",
    "lenovo-thinkpad-t14": "laptop-dark",
    "sony-wh-1000xm6": "headphones",
    "apple-airpods-pro-3": "earbuds",
    "apple-watch-series-11": "watch-apple",
    "samsung-galaxy-watch-8": "watch-samsung",
    "sony-playstation-5-pro": "console",
    "sony-alpha-7-iv": "camera",
    "jbl-charge-6": "speaker",
    "apple-ipad-pro-m4": "tablet",
    "lg-ultragear-27": "monitor",
    "logitech-mx-master-4": "mouse",
    "anker-737-powerbank": "powerbank",
}


def main():
    for slug, kind in PRODUCTS.items():
        image = render(kind)
        path = OUT / f"{slug}.jpg"
        image.save(path, "JPEG", quality=90, optimize=True)
        print("wrote", path.relative_to(ROOT))


if __name__ == "__main__":
    main()
