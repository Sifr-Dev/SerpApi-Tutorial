<div dir="rtl" align="right">

# مسار استخدام عربي: استعلام عربي مع `hl` و`gl` و`location`

> **مستقل:** هذا الملف جزء من عرض مستقل، وليس توثيقًا رسميًا من SerpApi ولا
> حزمة تطوير رسمية، ولا صلة له بـ SerpApi. الصفحات الرسمية هي المرجع.

> **Independent:** this walkthrough belongs to an independent demonstration. It
> is not official SerpApi documentation and is not an official SDK.

الهدف: تتبّع استعلام عربي واحد من البداية إلى النهاية: بناء الطلب، والتحقق
منه دون اتصال، وتشغيله على خادم المحاكاة، ثم على الواجهة الحقيقية، مع توضيح
أثر كل من `hl` و`gl` و`location`. جميع الأوامر أدناه نُفّذت فعليًا، ومخرجاتها
محفوظة في [`examples/arabic-walkthrough.txt`](arabic-walkthrough.txt)، وهو
تسجيل طرفي حقيقي أُنشئ بالأمر `script` وليس صورة.

## 1. الاستعلام والوسائط

| العنصر | القيمة هنا | الأثر |
| --- | --- | --- |
| `q` | `قهوة` | الاستعلام نفسه، ويُرمَّز تلقائيًا |
| `hl` | `ar` | لغة الواجهة والنتائج، لا الدولة |
| `gl` | `eg` | سياق الدولة (مصر) |
| `location` | `Cairo,Egypt` | تضييق على مستوى المدينة، ويُقرن دائمًا بـ `gl` |

`hl` و`gl` مستقلان: الأول يغيّر لغة النتائج، والثاني يغيّر الدولة التي يُحسب
منها الترتيب. و`location` طبقة أضيق من `gl`، وتوصي الوثائق بقرنه مع `gl` كي
تتسق التصفية، كما توصي بالاسم الموحّد من
[Locations API](https://serpapi.com/locations-api) (`canonical_name`).

## 2. الخطوة الأولى: بناء الطلب والتحقق منه دون اتصال

يوضّح `--dry-run` الرابط الدقيق دون إرسال أي طلب ودون كشف المفتاح:

<div dir="ltr" align="left">

```bash
python3 -m serpapi_demo "قهوة" --hl ar --gl eg --location "Cairo,Egypt" --dry-run
```

</div>

المخرجات:

<div dir="ltr" align="left">

```text
Dry run · no HTTP request was made.
GET https://serpapi.com/search?engine=google&q=%D9%82%D9%87%D9%88%D8%A9&hl=ar&gl=eg&location=Cairo%2CEgypt&device=desktop&api_key=REDACTED

Parameters that would be sent:
  engine=google
  q=قهوة
  hl=ar
  gl=eg
  location=Cairo,Egypt
  device=desktop
  api_key=REDACTED

API key source: placeholder (dry run)
Official parameter reference: https://serpapi.com/search-api
```

</div>

ما الذي نلاحظه:

- الاستعلام العربي يظهر في الرابط بترميز URL بالنسبة المئوية
  (percent-encoding): `قهوة` → `%D9%82%D9%87%D9%88%D8%A9`، والفاصلة في
  `location` → `%2C`. يبني العميل الرابط عبر `urllib.parse` ولا يجمعه يدويًا.
- المفتاح يظهر دائمًا بصيغة `api_key=REDACTED`، حتى في وضع التشغيل الجاف
  (dry-run)، فلا يتسرب إلى السجلات أو المخرجات.
- ترتيب المعاملات ثابت (`engine`, `q`, `hl`, `gl`, `location`, `device`,
  ثم `start` عند الحاجة)، ما يجعل مقارنة الروابط ممكنة.

## 3. الخطوة الثانية: التشغيل دون اتصال على خادم المحاكاة

لا يحتاج هذا المسار مفتاحًا ولا شبكة؛ يبدأ `--mock` خادمًا محليًا على
`127.0.0.1` بمنفذ عشوائي ويعيد بيانات اصطناعية:

<div dir="ltr" align="left">

```bash
python3 -m serpapi_demo --mock "قهوة" --hl ar --gl eg --location "Cairo,Egypt" --pages 2
```

</div>

شكل المخرجات (البيانات اصطناعية، وروابطها تشير إلى `example.com`):

<div dir="ltr" align="left">

```text
SerpApi Google Search · independent demonstration
Not an official SerpApi SDK. Official docs: https://serpapi.com/search-api
Mode: offline mock with synthetic fixtures (no network calls)

Page 1 · start=0 · status=Success · 10 organic result(s)
  1. القهوة - ويكيبيديا
     https://example.com/ar/coffee/wikipedia
     القهوة مشروب يُحضَّر من حبوب البن المحمّصة، وهي بذور ثمار نبات البن.
  ...

Page 2 · start=10 · status=Success · 3 organic result(s)
  11. درجات التحميص والنكهة
     https://example.com/ar/coffee/roast-profiles
     التحميص الفاتح يحافظ على طابع الأصل، والغامق يضيف نكهات الكراميل والدخان.
  ...

Done: 2 page(s), 13 organic result(s), 13 unique link(s).
```

</div>

- الصفحتان هما الإزاحتان `start=0` و`start=10`، أي تصفّح صفحات النتائج
  (pagination) بخطوة 10 كما هو موثّق.
- خادم المحاكاة يختار البيانات بحسب `hl` و`start` فقط، ولا يغيّر النتائج بسبب
  `location`؛ وهذا مقصود لأنه يعيد مستندات ثابتة وليس محاكيًا لترتيب Google.
  أما الاستدعاء الحقيقي فيمرّر كل المعاملات إلى SerpApi.
- التوقف عند الصفحة الثانية سببه غياب `serpapi_pagination.next` في بيانات
  المحاكاة، لا حد `--pages` وحده.
- العدد 13 (`10 + 3`) هو عدد البيانات الاصطناعية المرفقة، وليس عددًا حقيقيًا.

## 4. الخطوة الثالثة: الاستعلام نفسه على الواجهة الحقيقية

يتطلب هذا المسار مفتاحًا في متغيّر البيئة أو في `--api-key`، ويستهلك من حصة
الخطة:

<div dir="ltr" align="left">

```bash
set -a; . ./.env; set +a
python3 -m serpapi_demo "Arabic developer community Egypt" \
  --hl ar --gl eg --location "Cairo,Egypt" --pages 2 --json
```

</div>

الاستدعاء الحقيقي المسجّل في 2025-01-06 (بمفتاح قدّمه صاحب المشروع، ومخفي في
كل المخرجات) أعاد الشكل التالي:

- `Page 1 · start=0 · status=Success` ثم `Page 2 · start=10 · status=Success`.
- `serpapi_pagination.next` موجود في الصفحتين، لذلك توقف `--pages 2` عندهما.
- الإجمالي: `Done: 2 page(s), 19 organic result(s), 19 unique link(s).`
- `request_url` يحمل `api_key=REDACTED`، ولم يتضمن ملف المخرجات أي مفتاح.

العدد الحقيقي (19) يختلف عن عدد المحاكاة (13) لأن بيانات المحاكاة اصطناعية
ثابتة. ولا تُرفع الاستجابة الحقيقية إلى المستودع لأنها تحتوي بيانات نتائج
ومعرّفات بحث حقيقية.

## 5. مخرجات JSON لاستخدامها في كود آخر

<div dir="ltr" align="left">

```bash
python3 -m serpapi_demo --mock "قهوة" --hl ar --gl eg --pages 2 --json \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["mode"], [(p["start"], len(p["response"]["organic_results"])) for p in d["pages"]], d["request_url"])'
```

</div>

<div dir="ltr" align="left">

```text
mock [(0, 10), (10, 3)] http://127.0.0.1:45045/search?engine=google&q=%D9%82%D9%87%D9%88%D8%A9&hl=ar&gl=eg&device=desktop&api_key=REDACTED
```

</div>

المستند يحمل `query` و`request_url` (بعد إخفاء المفتاح) و`mode`
(`mock` أو `live`) ومصفوفة `pages`، وفي كل عنصر `start` والاستجابة المحللة
`response`. المنفذ في الرابط عشوائي ويتغيّر في كل تشغيل.

## 6. رموز الخروج

| الرمز | المعنى | مثال من هذا المسار |
| --- | --- | --- |
| `0` | نجاح جمع الصفحات | `python3 -m serpapi_demo --mock "قهوة" --pages 2` |
| `1` | فشل API موثّق (أو خطأ نقل) | `python3 -m serpapi_demo --mock "demo-error-429"` |
| `2` | خطأ إعداد محلي قبل أي طلب | `python3 -m serpapi_demo --mock "قهوة" --start 15` |

مثال `2` مرفوض محليًا لأن `--start` يجب أن يكون من مضاعفات 10، ولا تُرسَل
إزاحة غير موثّقة إلى الخادم أصلًا.

## 7. الحصص وإعادة المحاولة

- إعادة المحاولة معطّلة افتراضيًا (`--retries 0`)؛ فعّل `--retries N` عند
  الحاجة إلى تأخير أُسّي متزايد (1s, 2s, 4s… بحد أقصى 20s) لحالات `429`
  و`500` و`503` وأخطاء النقل.
- الحالة `429` غامضة: قد تعني تجاوز الحد أو نفاد عمليات البحث في الحساب؛
  والإعادة لا تصلح حسابًا منتهيًا، ولهذا لا يُعيد العرض المحاولة تلقائيًا.
- الطلبات المتطابقة تُخدَم من نتائج مُخزَّنة مؤقتًا لمدة ساعة، وهي مجانية وفق
  الوثائق؛ استخدم `--no-cache` لتجاوزها عند الحاجة إلى نتيجة طازجة.
- للاستدعاءات الحقيقية عبر بروكسي/وسيط (proxy) استخدم `--endpoint`، وهو خيار
  متقدم مخفي من `--help`.

## 8. الخلاصة

المسار الافتراضي في هذا العرض هو `--mock` مع الاختبارات دون اتصال: قابل
للتكرار، ولا يحتاج مفتاحًا. والاستدعاء الحقيقي خطوة اختيارية موثّقة أعلاه
تستهلك من الحصة، ويبقى المفتاح خارج المستودع في ملف `.env` المستبعد من Git.

</div>

