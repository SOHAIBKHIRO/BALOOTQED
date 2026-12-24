<div dir="rtl">

# نشرة البلوت

[![tests](https://github.com/SOHAIBKHIRO/BALOOTQED/actions/workflows/tests.yml/badge.svg)](https://github.com/SOHAIBKHIRO/BALOOTQED/actions/workflows/tests.yml)

قيد نشرة البلوت من الجوال، مع شريط نتيجة مباشر للبث في OBS. الحكم يسجل، والمشاهدون يشوفون المشترى والنقاط في نفس اللحظة تقريباً.

**الموقع:** https://baloot-live.onrender.com

![شريط البث](docs/overlay.png)

## الواجهات

<table>
  <tr>
    <th>القيد</th>
    <th>الفوز بالصكة</th>
    <th>إعدادات البث</th>
  </tr>
  <tr>
    <td><img src="docs/score.png" width="250" alt="شاشة القيد"></td>
    <td><img src="docs/winner.png" width="250" alt="بطاقة الفوز في جوال الحكم"></td>
    <td><img src="docs/obs.png" width="250" alt="معاينة الشريط وإعداداته ورابط OBS"></td>
  </tr>
</table>

**بطاقة الفوز على البث:**

![بطاقة الفوز على البث](docs/stream-winner.png)

## المزايا

- **قيد سريع:** صن وحكم وأشكل، واختيار الشكل والفريق المشتري، ثم النقاط.
- **بدون حساب:** أي أحد يفتح الموقع ويقيّد على طول، ونشرته تنحفظ في متصفحه.
- **شريط للبث:** رابط خاص لكل حساب يركب في OBS بخلفية شفافة، وتغيّر حجمه وبعده عن أعلى الشاشة مع معاينة في الموقع.
- **أسماء الفرق:** اضغط على اسم الفريق وغيّره، ويتغير في البث معه.
- **تراجع منفصل:** الزر العلوي للمشترى والسفلي للنشرة، وتقدر تعدل أو تحذف أي جولة.
- **بطاقة فوز:** كأس واسم الفائز في شاشة الحكم وفي البث عند الوصول إلى 152. وإذا وصلها الفريقان، الفوز للأعلى.
- **كمّل أو ابدأ من جديد:** بعد الفوز ابدأ صكة جديدة، أو أغلق البطاقة وكمّل نفس الصكة.
- **ما تضيع النقاط:** إعادة إرسال نفس الحركة بعد انقطاع الشبكة ما تنحسب مرتين.

## الاستخدام في البث

1. افتح الموقع، ومن لوحة **OBS** أنشئ حساب. نشرتك الحالية تنتقل معك.
2. انسخ رابط OBS وأضفه كمصدر **Browser** بمقاس 1920×1080.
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

## النشر على Render مع Neon

1. أنشئ قاعدة بيانات في [Neon](https://neon.com) وانسخ رابط الاتصال.
2. في [Render](https://render.com) اختر **New ← Blueprint** واربط المستودع. الإعدادات جاهزة في `render.yaml`.
3. الصق رابط Neon في `DATABASE_URL`.

الخطة المجانية في Render توقف الموقع بعد 15 دقيقة بدون زوار، وأول فتحة بعدها تاخذ حوالي دقيقة.

### متغيرات البيئة

| المتغير | الوصف | مطلوب |
|---|---|---|
| `DATABASE_URL` | رابط Postgres. بدونه يستخدم SQLite | على Render |
| `BALOOT_SECRET` | مفتاح عشوائي طويل لتوقيع الجلسات ونشرات الزوار | على Render |
| `SIGNUP_CODE` | إذا انحط، ما ينفتح حساب جديد إلا بهذا الرمز | لا |
| `BALOOT_DATA` | مكان ملفات SQLite | لا |
| `HOST` و`PORT` | عنوان السيرفر ومنفذه (`0.0.0.0` و`8090`) | لا |

### أوامر الإدارة

</div>

```bash
python app.py check-db                  # يتأكد من الاتصال بقاعدة البيانات
python app.py reset-password <username>  # كلمة مرور جديدة لحساب نسيها صاحبه
```

<div dir="rtl">

الأمر الثاني يشتغل على القاعدة المحددة في `DATABASE_URL`، وبدونها على الملف المحلي.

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

تشتغل على SQLite. ولتجربتها على Postgres حط رابط **قاعدة تجارب** في `TEST_DATABASE_URL`، لأنها تحذف جدول `baloot_users`. وGitHub Actions يشغلها على الاثنين مع كل رفع.

## الأمان والخصوصية

- كلمات المرور تنحفظ مشفرة باتجاه واحد (scrypt)، والموقع ما يطلب إيميل ولا رقم جوال.
- محاولات الدخول وفتح الحسابات محدودة، وتغيير كلمة المرور يطلّع الأجهزة الثانية.
- نشرة الزائر موقّعة في متصفحه، وما تنحفظ في قاعدة البيانات إلا إذا أنشأ حساب أو سجل الدخول.
- رابط OBS للعرض فقط، وأي أحد معه الرابط يشوف النشرة.

## الحقوق

الواجهات بخط [ثمانية](https://ask.thmanyah.com/hc/en-001/articles/45993930027281-Thmanyah-Font-for-Everyone)، وحقوقه لشركة ثمانية وله رخصته الخاصة، فملفاته غير مرفقة في المستودع. بدونها يشتغل الموقع بخط الجهاز.

لإضافته، نزّله من ثمانية وحط ملفات `thmanyahsans-Regular` و`Medium` و`Bold` و`Black` بصيغة `woff2` في `baloot/static/font`، وشغّل الموقع مرة وحدة. ينسخها لقاعدة البيانات المحددة في `DATABASE_URL`، أو للملف المحلي بدونها.

</div>
