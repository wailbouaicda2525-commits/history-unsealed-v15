# 📚 إشهار الكتاب — يوتيوب برك

**طلب المالك (2026-12-02):** «فاليوتوب برك … دير اعلان لكتابنا لكي شيتروه، قولهم بلي كاين ف أمازون. هز صورة و حطها ثاني في اخر الفيديو. دير حاجة احترافية. فقط في اليوتوب.»

---

## 1. واش يتزاد في كل فيديو

كارت إشهار سينمائي **يتلزق بعد نهاية القصة** (ماشي فوقها)، غير في نسخة **YouTube Shorts**:

| العنصر | القيمة |
|---|---|
| الكتاب | **HISTORY UNSEALED — 25 Hidden Turning Points That Secretly Rewrote America & The Modern World** |
| الطبعة | Collector's Illustrated Edition |
| الرابط | https://www.amazon.com/dp/B0GYB2WDDW |
| الثمن المعروض | Kindle **$8.99** • **مجاني مع Kindle Unlimited** |
| مدة الكارت | 6.8 – 10 ثواني (تتقدّر على قد صوت المعلّق) |
| القياس | 1080×1920، 30 fps، H.264 + AAC — نفس مواصفات YouTube Shorts الرسمية |
| الصوت | نفس معلّق القناة بالإنجليزية + الموسيقى السينمائية |

**واش يبان في الكارت:**
1. صورة الغلاف الحقيقية تاع أمازون، مجسّمة **3D** (كعب، أوراق مذهّبة، ظل، إطار ذهبي).
2. حركة بطيئة (push-in) + طفو خفيف + ظهور تدريجي للعناصر.
3. زر أحمر **OUT NOW ON AMAZON** مع لمعة ذهبية تعدّي عليه كل ~2.6 ثانية.
4. الثمن + الرابط `amazon.com/dp/B0GYB2WDDW` مكتوب على الشاشة.
5. سهمين + **LINK IN THE DESCRIPTION**.

كل العناصر داخل **الصندوق الآمن تاع Shorts (900×1350)** — يعني أزرار يوتيوب والعنوان تاع أسفل الشاشة **ما يغطّيو حتى حاجة**.

---

## 2. فيسبوك: ما فيه حتى إشهار

- الماستر المشترك يترندر بـ `show_outro=False` و `show_midroll_ad=False` → **ما فيه لا إشهار وسطاني لا إشهار أخير**.
- الكارت يتزاد **من بعد** `build_platform_masters()`، على `masters["youtube_shorts"]` برك.
- نسخة **Facebook Reels = القصة صافية**، بلا كتاب، وبلا رابط.

---

## 3. الغلاف

1. أول محاولة: الغلاف الحيّ من أمازون (`81VEVmSTg5L._SL1500_.jpg`) — يتنزّل مرة وحدة ويتخبّى في `assets/book_amazon_B0GYB2WDDW.jpg`.
2. إذا ما كانش نت: يستعمل `assets/book2_cover.png` ويطبع العنوان الحقيقي عليه.

**باش تبدّل الغلاف بنفسك:** حط الصورة في `assets/book_amazon_B0GYB2WDDW.jpg` وخلاص — النظام يستعملها نيشان.

---

## 4. الوصف تاع يوتيوب

الكتاب ولّى **أول حاجة** في الوصف (قبل "…more"):

```
📚 GET THE BOOK — HISTORY UNSEALED: 25 Hidden Turning Points That Secretly
Rewrote America & The Modern World (Collector's Illustrated Edition)
👉 Amazon Kindle ($8.99 • FREE with Kindle Unlimited): https://www.amazon.com/dp/B0GYB2WDDW
As seen at the end of this Short.
```

---

## 5. الحماية

- إذا القصة طويلة وما بقاش مجال تحت سقف **180 ثانية** → الكارت يتخطّى، والفيديو يتنشر عادي.
- أي مشكل في الكارت (نت، غلاف، ffmpeg) → **ما يحبسش النشر**، يتسجّل في اللوغ وخلاص.
- كل رن يخلّي دليل في `state/delivery_audit/last_book_promo.json` + صورة `last_book_promo_card.jpg`.

---

## 6. الإعدادات

`channel_config.json` → `book_promo`:

```json
{ "enabled": true, "platform": "youtube_shorts", "facebook_reels": false,
  "placement": "end_card_after_story", "voiceover": true, "asin": "B0GYB2WDDW" }
```

باش تحبس الإشهار: بدّل `"enabled": false`.

---

## 7. التجربة يدويًا

```bash
python3 book_promo_youtube.py                        # تقرير JSON
python3 book_promo_youtube.py --card-only --work-dir /tmp/book_promo
python3 book_promo_youtube.py --master short.mp4 --work-dir /tmp/book_promo
python3 tools/test_book_promo_youtube.py             # 64 اختبار
```

**الاختبارات: 64/64** — الرابط والثمن، الإنجليزية، الصندوق الآمن، التخطيط، التلاشي، سقف 180 ثانية، الربط تاع يوتيوب-برك، و**دمج حقيقي بـ ffmpeg** (قصة + كارت).
