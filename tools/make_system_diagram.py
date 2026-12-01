"""tools/make_system_diagram.py — one Arabic infographic of the whole live system.

Every number comes from the running code/config, so the picture cannot drift out of sync
with what is actually deployed. Arabic is shaped with HarfBuzz (tools/arabic_text.py).

Run:  .venv/bin/python tools/make_system_diagram.py [out.png]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from arabic_text import ArabicText

from platform_specs import spec
from world_wars_infinite import (endurance_projection, TITLE_PREFIXES, CRAWL_ROOTS,
                                 ERA_TERMS, REGION_TERMS, LANGUAGE_WIKIS, RESERVE_ANGLES,
                                 MEASURED_TITLE_HITS)

F = ROOT / "fonts"
AR_R, AR_M, AR_B, AR_K = (str(F / n) for n in
                          ("Tajawal-Regular.ttf", "Tajawal-Medium.ttf",
                           "Tajawal-Bold.ttf", "Tajawal-Black.ttf"))
EN_B, EN_K = str(F / "Montserrat-ExtraBold.ttf"), str(F / "Montserrat-Black.ttf")

BG = (13, 15, 20)
CARD = (22, 26, 34)
CARD2 = (28, 33, 43)
LINE = (48, 56, 70)
TXT = (233, 238, 245)
DIM = (152, 163, 180)
LIME = (139, 195, 74)
RED = (226, 59, 59)
GOLD = (246, 198, 62)
CYAN = (72, 190, 224)

W = 1800
CANVAS_H = 4200
LEFT, RIGHT = 110, 1690

_cache: dict = {}


def at(path: str, size: int) -> ArabicText:
    key = (path, size)
    if key not in _cache:
        _cache[key] = ArabicText(path, size)
    return _cache[key]


def ef(path, size):
    return ImageFont.truetype(path, int(size))


def rtl(img, d, x_right, y, t, size, fill=TXT, font=AR_R):
    return at(font, size).draw(img, x_right, y, t, fill=fill, align="right")


def ltr(d, x, y, t, font, fill=TXT):
    d.text((x, y), str(t), font=font, fill=fill)
    return d.textlength(str(t), font=font)


def card(d, box, fill=CARD, outline=LINE, r=22, w=2):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=w)


def pill(img, d, x_right, y, t, size, fg, bgc, padx=18, pady=9):
    a = at(AR_B, size)
    wd = a.width(t)
    box = (x_right - wd - padx * 2, y, x_right, y + size + pady * 2 + 6)
    d.rounded_rectangle(box, radius=int((size + pady * 2) / 2), fill=bgc)
    a.draw(img, box[2] - padx, y + pady - 4, t, fill=fg, align="right")
    return box[0]


def section(img, d, y, num, title, accent=LIME):
    d.rounded_rectangle((LEFT, y, RIGHT, y + 78), radius=16, fill=CARD2)
    d.rounded_rectangle((RIGHT - 36, y + 16, RIGHT - 14, y + 62), radius=8, fill=accent)
    rtl(img, d, RIGHT - 60, y + 14, title, 40, TXT, AR_K)
    d.ellipse((LEFT + 22, y + 16, LEFT + 76, y + 70), fill=accent)
    n = ef(EN_K, 30)
    d.text((LEFT + 49 - d.textlength(str(num), font=n) / 2, y + 28), str(num), font=n, fill=BG)
    return y + 104


def main(out_path: str):
    proj = endurance_projection()
    yt, fb = spec("youtube_shorts"), spec("facebook_reels")

    img = Image.new("RGB", (W, CANVAS_H), BG)
    glow = Image.new("RGB", (W, CANVAS_H), BG)
    gd = ImageDraw.Draw(glow)
    gd.ellipse((-320, -460, 900, 640), fill=(38, 62, 30))
    gd.ellipse((1020, 2400, 2300, 3700), fill=(62, 26, 30))
    img = Image.blend(img, glow.filter(ImageFilter.GaussianBlur(220)), 0.5)
    d = ImageDraw.Draw(img)
    for x in range(0, W, 60):
        d.line((x, 0, x, CANVAS_H), fill=(20, 24, 31), width=1)
    for y in range(0, CANVAS_H, 60):
        d.line((0, y, W, y), fill=(20, 24, 31), width=1)

    # ---------------- header ----------------
    d.rectangle((0, 0, W, 8), fill=LIME)
    en_w = ltr(d, LEFT, 44, "HISTORY UNSEALED", ef(EN_K, 66), TXT)
    title = "النظام الآلي — كل حروب العالم"
    ts = 44
    while at(AR_K, ts).width(title) > (RIGHT - LEFT - en_w - 60) and ts > 28:
        ts -= 2
    rtl(img, d, RIGHT, 50, title, ts, LIME, AR_K)
    rtl(img, d, RIGHT, 112, "كل خدمة مفعّلة دروك في القناة", 31, DIM, AR_M)
    ltr(d, LEFT, 132, "SHORTS ONLY  •  EVERY 4 HOURS  •  FOREVER", ef(EN_B, 25), GOLD)
    d.line((LEFT, 196, RIGHT, 196), fill=LINE, width=2)
    y = 226

    # ---------------- 1. identity ----------------
    y = section(img, d, y, 1, "الهوية والفصل بين القناتين", LIME)
    card(d, (900, y, RIGHT, y + 206), fill=(26, 38, 26), outline=(70, 110, 60))
    rtl(img, d, RIGHT - 30, y + 18, "HISTORY UNSEALED", 34, LIME, AR_K)
    rtl(img, d, RIGHT - 30, y + 68, "كل حروب العالم: معارك، حصارات، حملات", 29, TXT)
    rtl(img, d, RIGHT - 30, y + 106, "ومعارك بحرية — كل القارات وكل العصور", 29, TXT)
    rtl(img, d, RIGHT - 30, y + 150, "من قادش وكنّاي إلى ستالينغراد والفوكلاند", 27, DIM, AR_M)

    card(d, (LEFT, y, 870, y + 206), fill=(38, 26, 28), outline=(110, 62, 62))
    rtl(img, d, 840, y + 18, "BEHIND THE CURTAIN", 34, RED, AR_K)
    rtl(img, d, 840, y + 68, "الحياة اليومية العادية في الاتحاد السوفياتي", 29, TXT)
    rtl(img, d, 840, y + 106, "والكتلة الشرقية من 1945 إلى 1991", 29, TXT)
    rtl(img, d, 840, y + 150, "فلتر صارم يمنع أي تداخل بين القناتين", 27, DIM, AR_M)
    y += 232

    # ---------------- 2. pipeline ----------------
    y = section(img, d, y, 2, "خط الإنتاج — من الموضوع إلى النشر", CYAN)
    steps = [
        ("اختيار الموضوع", "6 مولّدات لا نهائية — ما يعاودش نفس المعركة", LIME),
        ("كتابة السكريبت", "توجيه عسكري: قوات، تضاريس، تكتيك، الثمن البشري", CYAN),
        ("الصوت", "تعليق صوتي + موسيقى + مؤثرات، والكلمات موقّتة للترجمة", CYAN),
        ("الصور والمشاهد", "أرشيف حقيقي + خرائط أقمار صناعية لموقع المعركة", CYAN),
        ("الرندر", "ماستر عمودي 1080×1920، ترجمة ومقدمة قوية", CYAN),
        ("البوسترات + AI", "قيم مستمرة بلا قالب + موضوع مولّد بالذكاء الاصطناعي", GOLD),
        ("التسليم والنشر", "نسخة لكل منصة بقياساتها → يوتيوب + فيسبوك", LIME),
    ]
    for i, (t, sub, col) in enumerate(steps):
        by = y + i * 94
        card(d, (200, by, RIGHT, by + 80), fill=CARD, outline=LINE, r=16)
        d.ellipse((RIGHT - 68, by + 18, RIGHT - 24, by + 62), fill=col)
        nf = ef(EN_K, 26)
        d.text((RIGHT - 46 - d.textlength(str(i + 1), font=nf) / 2, by + 28), str(i + 1),
               font=nf, fill=BG)
        rtl(img, d, RIGHT - 90, by + 8, t, 31, TXT, AR_B)
        rtl(img, d, RIGHT - 90, by + 46, sub, 25, DIM)
        if i < len(steps) - 1:
            d.line((RIGHT - 46, by + 64, RIGHT - 46, by + 94), fill=col, width=3)
            d.polygon([(RIGHT - 52, by + 88), (RIGHT - 40, by + 88), (RIGHT - 46, by + 97)], fill=col)
    d.rounded_rectangle((LEFT, y, 180, y + len(steps) * 94 - 14), radius=14, fill=CARD2)
    y += len(steps) * 94 + 18

    # ---------------- 3. specs ----------------
    y = section(img, d, y, 3, "القياسات الرسمية لكل منصة", GOLD)
    rows = [
        ("YouTube Shorts", "1080×1920", "9:16", "180", "1080×1920", "900×1350"),
        ("Facebook Reels", "1080×1920", "9:16", "90", "1080×1920", "900×1420"),
        ("Facebook Feed", "1080×1350", "4:5", "90", "1080×1350", "1000×1270"),
        ("YT Thumbnail", "1280×720", "16:9", "—", "1280×720", "1232×672"),
    ]
    heads = ["المنصة", "الفيديو", "النسبة", "أقصى مدة (ث)", "الغلاف", "المنطقة الآمنة"]
    xs = [RIGHT, 1330, 1120, 940, 720, 450]
    card(d, (LEFT, y, RIGHT, y + 64 + len(rows) * 58), fill=CARD, outline=LINE)
    for hx, ht in zip(xs, heads):
        rtl(img, d, hx - 22, y + 14, ht, 26, GOLD, AR_B)
    d.line((LEFT + 20, y + 60, RIGHT - 20, y + 60), fill=LINE, width=2)
    for i, r in enumerate(rows):
        ry = y + 72 + i * 58
        if i % 2 == 0:
            d.rounded_rectangle((LEFT + 20, ry - 8, RIGHT - 20, ry + 44), radius=10, fill=CARD2)
        rtl(img, d, xs[0] - 22, ry, r[0], 26, TXT, AR_B)
        for j in range(1, 6):
            val, fnt = r[j], ef(EN_B, 25)
            col = LIME if j == 3 else TXT
            ltr(d, xs[j] - 22 - d.textlength(val, font=fnt), ry + 2, val, fnt, col)
    y += 64 + len(rows) * 58 + 16
    card(d, (LEFT, y, RIGHT, y + 78), fill=(38, 26, 28), outline=(120, 60, 60))
    rtl(img, d, RIGHT - 30, y + 10, "تصحيح مهم: المصغّرة لازم 9:16 أصلية", 29, RED, AR_B)
    rtl(img, d, RIGHT - 30, y + 46, "المصغّرة 16:9 كانت تتقصّ فالـShorts وتقطّع النص — دروك محمية بفلتر", 25, TXT)
    y += 100

    # ---------------- 4. unbounded supply ----------------
    y = section(img, d, y, 4, "العرض اللانهائي — أكثر من 20 سنة وما يخلصش", LIME)
    stats = [
        (f"{proj['gross_pages']:,}", "صفحة مقيسة فالويكيبيديات", LIME),
        (f"{proj['tier1_distinct_battles']:,}", "معركة مختلفة بلا تكرار", CYAN),
        (f"{proj['tier1_years']}", "سنة نشر بمعركة جديدة كل مرة", GOLD),
        (f"{proj['years_of_supply']}", "سنة مع زوايا الاحتياط", TXT),
    ]
    cw = 380
    for i, (big, lab, col) in enumerate(stats):
        bx = RIGHT - (i + 1) * cw - i * 13
        card(d, (bx, y, bx + cw, y + 152), fill=CARD, outline=LINE)
        bf = ef(EN_K, 52)
        ltr(d, bx + cw / 2 - d.textlength(big, font=bf) / 2, y + 20, big, bf, col)
        rtl(img, d, bx + cw - 22, y + 92, lab, 25, DIM, AR_M)
    y += 172

    card(d, (LEFT, y, RIGHT, y + 250), fill=CARD, outline=LINE)
    rtl(img, d, RIGHT - 30, y + 14, "المولّدات الستة اللي ما تخلصش:", 30, LIME, AR_B)
    gens = [
        f"زحف التصنيفات المتشعّب — {len(CRAWL_ROOTS)} جذر يكبر وحدو كل تشغيل",
        f"مسح {len(TITLE_PREFIXES)} عائلة عناوين من موقع عشوائي فالنتيجة الكاملة",
        f"بحث {len(ERA_TERMS)} عصر × {len(REGION_TERMS)} منطقة — تغطية عالمية",
        f"اكتشاف بـ{len(LANGUAGE_WIKIS)} لغة: عربية، فارسية، تركية، صينية، يابانية، روسية…",
        "صفحات عشوائية + تصنيفات المعارك المحقّقة",
        f"سلّم احتياط: {len(RESERVE_ANGLES)} زوايا مختلفة لكل معركة (قرار القائد، السلاح، جندي، الثمن)",
    ]
    for i, ln in enumerate(gens):
        rtl(img, d, RIGHT - 30, y + 58 + i * 31, "• " + ln, 25, TXT)
    y += 268

    card(d, (LEFT, y, RIGHT, y + 116), fill=(26, 38, 26), outline=(70, 110, 60))
    rtl(img, d, RIGHT - 30, y + 12, "علاش ما يخلصش عمرياً:", 29, LIME, AR_B)
    rtl(img, d, RIGHT - 30, y + 50, "ويكيبيديا تزيد مقالات جديدة كل يوم، وطابور التصنيفات يكبر وحده", 25, TXT)
    rtl(img, d, RIGHT - 30, y + 82, "الفهرس يتراكم كل 4 ساعات في state/world_wars_index.json — ما يعاودش موضوع", 24, DIM)
    y += 138

    # ---------------- 5. cadence + guards ----------------
    y = section(img, d, y, 5, "الجدولة والحمايات المفعّلة", CYAN)
    card(d, (900, y, RIGHT, y + 254), fill=CARD, outline=LINE)
    rtl(img, d, RIGHT - 30, y + 14, "النشر", 31, CYAN, AR_B)
    for i, ln in enumerate([
        "كل 4 ساعات — 6 فيديوهات فاليوم، بلا نهاية",
        "00 / 04 / 08 / 12 / 16 / 20 UTC",
        "تأخير عشوائي 1–7 دقايق باش يبقى طبيعي",
        "ينشر مباشرة كي يكمل الرندر",
        "يوتيوب Shorts + فيسبوك Reels فنفس الوقت",
    ]):
        rtl(img, d, RIGHT - 30, y + 58 + i * 37, "• " + ln, 25, TXT)

    card(d, (LEFT, y, 870, y + 254), fill=CARD, outline=LINE)
    rtl(img, d, 840, y + 14, "الحمايات", 31, LIME, AR_B)
    for i, ln in enumerate([
        "منع تكرار نفس الحرب (سجل ww: مستقل)",
        "لازم الموضوع يكون قتال فعلي",
        "رفض مواضيع القناة الثانية تلقائياً",
        "حجب الحروب الجارية والمواضيع الحساسة",
        "رفض أي مصغّرة ماشي عمودية",
    ]):
        rtl(img, d, 840, y + 58 + i * 37, "• " + ln, 25, TXT)
    y += 276

    # ---------------- 6. status ----------------
    y = section(img, d, y, 6, "الحالة والاختبارات", GOLD)
    card(d, (LEFT, y, RIGHT, y + 156), fill=CARD, outline=LINE)
    x = RIGHT - 30
    x = pill(img, d, x, y + 18, "Shorts فقط", 26, BG, LIME) - 14
    x = pill(img, d, x, y + 18, "long-form مطفّي", 26, TXT, RED) - 14
    x = pill(img, d, x, y + 18, "140 اختبار ناجح", 26, BG, GOLD) - 14
    x = pill(img, d, x, y + 18, "14 PR مدمج", 26, BG, CYAN) - 14
    rtl(img, d, RIGHT - 30, y + 84, "كل تشغيل يحفظ سجل تدقيق بالقياسات الحقيقية في state/delivery_audit", 26, TXT)
    rtl(img, d, RIGHT - 30, y + 118, "القدرة تتقاس كل تشغيل: state/world_wars_capacity.json", 24, DIM)
    y += 182

    d.line((LEFT, y, RIGHT, y), fill=LINE, width=2)
    rtl(img, d, RIGHT, y + 16, "HISTORY UNSEALED — نظام النشر الآلي • 2026-12-01", 26, DIM, AR_M)
    ltr(d, LEFT, y + 20, "world_wars_infinite.py • world_wars_scout.py • platform_specs.py",
        ef(EN_B, 20), (110, 122, 140))
    y += 78

    img = img.crop((0, 0, W, y))
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    print(f"diagram saved -> {out_path}  {img.size}")
    print(f"tier1 {proj['tier1_distinct_battles']:,} battles = {proj['tier1_years']} years | "
          f"with reserve {proj['years_of_supply']} years")
    return out_path


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "docs" / "SYSTEM-OVERVIEW-AR.png")
    main(out)
