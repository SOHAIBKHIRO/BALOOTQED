<div dir="rtl">

# نشرة البلوت

[![tests](https://github.com/SOHAIBKHIRO/BALOOTQED/actions/workflows/tests.yml/badge.svg)](https://github.com/SOHAIBKHIRO/BALOOTQED/actions/workflows/tests.yml)

قيد نشرة البلوت من الجوال، مع شريط نتيجة مباشر للبث في OBS، عرضي أو طولي للتيك توك. الحكم يسجل، والمشاهدون يشوفون المشترى والنقاط في نفس اللحظة تقريباً.

**الموقع:** https://baloot-live.onrender.com

![شريط البث](docs/overlay.png)

## الواجهات

### جوال الحكم

<table>
  <tr>
    <th>القيد</th>
    <th>الفوز بالصكة</th>
    <th>إعدادات البث</th>
  </tr>
  <tr>
    <td><img src="docs/score.png" width="250" alt="شاشة القيد"></td>
    <td><img src="docs/winner.png" width="250" alt="بطاقة الفوز في جوال الحكم"></td>
    <td><img src="docs/obs.png" width="250" alt="اختيار شكل البث ومعاينة الشريط"></td>
  </tr>
</table>

### البث العرضي 1920×1080

![بطاقة الفوز على البث العرضي](docs/stream-winner.png)

### البث الطولي 1080×1920 (تيك توك)

<table>
  <tr>
    <th>الشريط</th>
    <th>الفوز بالصكة</th>
    <th>إعداداته في الموقع</th>
  </tr>
  <tr>
    <td><img src="docs/tall.png" width="250" alt="الشريط على البث الطولي"></td>
    <td><img src="docs/tall-winner.png" width="250" alt="بطاقة الفوز على البث الطولي"></td>
    <td><img src="docs/obs-tall.png" width="250" alt="معاينة الشكل الطولي في الموقع"></td>
  </tr>
</table>

## التقنيات

Python وFlask، وPostgres أو SQLite، وواجهات JavaScript وCSS بدون أي إطار عمل.

## المزايا

- **قيد سريع:** صن وحكم وأشكل، واختيار الشكل والفريق المشتري، ثم النقاط.
- **بدون حساب:** أي أحد يفتح الموقع ويقيّد على طول، ونشرته تنحفظ في متصفحه.
- **شريط للبث:** رابط خاص لكل حساب يركب في OBS بخلفية شفافة، وتغيّر حجمه وبعده عن أعلى الشاشة مع معاينة في الموقع.
- **عرضي وطولي:** نفس الرابط يشتغل على 1920×1080 وعلى 1080×1920 لبث التيك توك، ولكل شكل حجمه ومكانه.
- **أسماء الفرق:** اضغط على اسم الفريق وغيّره، ويتغير في البث معه.
- **تراجع منفصل:** الزر العلوي للمشترى والسفلي للنشرة، وتقدر تعدل أو تحذف أي جولة.
- **بطاقة فوز:** كأس واسم الفائز في شاشة الحكم وفي البث عند الوصول إلى 152. وإذا وصلها الفريقان، الفوز للأعلى.
- **كمّل أو ابدأ من جديد:** بعد الفوز ابدأ صكة جديدة، أو أغلق البطاقة وكمّل نفس الصكة.
- **ما تضيع النقاط:** إعادة إرسال نفس الحركة بعد انقطاع الشبكة ما تنحسب مرتين.

## الاستخدام في البث

1. افتح الموقع، ومن لوحة **OBS** أنشئ حساب. نشرتك الحالية تنتقل معك.
2. انسخ رابط OBS وأضفه كمصدر **Browser** بمقاس 1920×1080، أو 1080×1920 للبث الطولي.
3. خل المصدر فوق الكاميرا في الترتيب.
4. سجّل الدخول بنفس الحساب من جوال الحكم وابدأ القيد.

لتغيير حجم الشريط أو مكانه، عدّله من لوحة **OBS** في الموقع واضغط **حفظ**.

## التشغيل على جهازك

يحتاج Python 3.12 أو أحدث.

**ويندوز:** شغّل `run.bat`، ويفتح الموقع على `http://localhost:8090`.

**أي نظام:**

</div>

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

<div dir="rtl">

بدون إعدادات، تنحفظ البيانات في ملف SQLite داخل مجلد `data`.

## بنية المشروع

</div>

```text
app.py                 entry point
baloot/
  game.py              scoring rules, no I/O
  web.py               Flask app: accounts, guests, API
  store.py             storage: Postgres or SQLite
  cli.py               server start and admin commands
  static/              referee screen, OBS overlay, winner card
tests/                 pytest suite
docs/                  README screenshots
render.yaml            Render deployment
run.bat                one-click start on Windows
```

<div dir="rtl">

## الاختبارات

</div>

```bash
pip install -r requirements-dev.txt
python -m pytest
```

<div dir="rtl">

GitHub Actions يشغلها على SQLite وPostgres مع كل رفع.

## الأمان والخصوصية

- كلمات المرور تنحفظ مشفرة باتجاه واحد (scrypt)، والموقع ما يطلب إيميل ولا رقم جوال.
- محاولات الدخول محدودة، ونشرة الزائر تنحفظ في متصفحه بس.
- رابط OBS للعرض فقط، وما يقدر أحد يعدل النشرة منه.

## الحقوق

الواجهات بخط [ثمانية](https://ask.thmanyah.com/hc/en-001/articles/45993930027281-Thmanyah-Font-for-Everyone)، وحقوقه لشركة ثمانية وله رخصته الخاصة، فملفاته غير مرفقة في المستودع. بدونها يشتغل الموقع بخط الجهاز.

</div>
