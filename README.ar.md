<div dir="rtl" align="right">

<p align="center"><img src="assets/brand/product.svg" alt="SerpApi" width="64" height="64"></p>

# SerpApi Google Search: عرض توضيحي مستقل

مثال صغير قابل للتشغيل بلغة Python لواجهة SerpApi لبحث Google. المكتبة
القياسية فقط. يعمل دون اتصال بخادم تجريبي، فتجربه دون مفتاح API.

> ليس توثيقًا رسميًا لـ SerpApi ولا حزمة تطوير رسمية. لا ارتباط بـ SerpApi.
> تبقى الصفحات الرسمية هي المرجع:
> [Google Search API](https://serpapi.com/search-api)،
> [الحالات ورموز الأخطاء](https://serpapi.com/api-status-and-error-codes)،
> [Pagination](https://serpapi.com/pagination).
> «SerpApi» و«Google» علامتان تجاريتان مملوكتان لأصحابهما.

```bash
git clone https://github.com/Sifr-Dev/SerpApi-Tutorial.git
cd SerpApi-Tutorial
python3 -m serpapi_demo --mock "coffee" --hl en --gl us --pages 3
```

يتطلب Python 3.9 أو أحدث. لا حاجة لمفتاح SerpApi إلا للبحث المباشر.

**النسخة الإنجليزية:** [README.md](README.md)

---

## المحتويات

- ما الذي يوضحه هذا المشروع
- ما ليس هذا المشروع
- المتطلبات
- الاستخدام بمفتاح حقيقي
- الإعدادات
- عقد الطلب
- الاستخدام
- التعامل مع الاستجابة
- تصفّح صفحات النتائج (pagination)
- معالجة الأخطاء
- الاختبارات
- سيناريوهات خادم المحاكاة
- بنية المشروع
- القيود
- الوثائق الرسمية

> ملاحظة: مخرجات سطر الأوامر تبقى بالإنجليزية لأنها أداة تقنية موجهة
> للمطوّرين، بينما هذا الدليل مكتوب بالعربية.

---

## ما الذي يوضحه هذا المشروع

- استدعاء `GET https://serpapi.com/search` مع `engine=google` والمعامل
  الإلزامي `q`.
- التخصيص اللغوي والجغرافي عبر `hl` (اللغة) و`gl` (الدولة).
- تمرير `location` على مستوى المدينة، إضافةً إلى `device` و
  `google_domain` و`no_cache`.
- تصفّح صفحات النتائج عبر `start` بخطوات من 10 كما هو موثّق.
- تحويل حالات HTTP الموثّقة (`400`, `401`, `403`, `404`, `410`, `429`,
  `500`, `503`) إلى استثناءات Python محددة النوع.
- كشف استجابة `200 OK` التي تكون `search_metadata.status` فيها `Error`.
- التعامل مع استجابة `Success` بلا نتائج عضوية على أنها نتيجة فارغة وليست
  فشلًا.
- إعادة المحاولة للحالات المؤقتة فقط، مع تأخير أُسّي متزايد واحترام ترويسة
  `Retry-After`.
- عدم طباعة مفتاح API أو حفظه على القرص.

يبقى الكود قريبًا من صيغة الطلب والاستجابة كي يسهل فحصهما.
`serpapi_demo/client.py` مسؤول عن بناء الرابط وHTTP وإعادة المحاولة وتصفّح
الصفحات، و`serpapi_demo/errors.py` عن ربط الحالات الموثّقة بالاستثناءات،
و`serpapi_demo/mock_server.py` عن خادم البيانات المحلي.

## ما ليس هذا المشروع

- ليس حزمة تطوير رسمية من SerpApi، ولا مشروعًا معتمدًا منها.
- ليس كاشطًا (scraper) لـ Google نفسه. كل طلب يذهب إلى نقطة نهاية SerpApi
  الموثّقة.
- ليس محاكيًا لترتيب Google. يعيد خادم المحاكاة مستندات اصطناعية ثابتة تغطي
  الحقول والحالات الموثّقة.
- ليس عميلًا كاملًا لكل محركات SerpApi أو معاملاتها. ينفّذ معاملات Google
  Search المذكورة أدناه فقط.
- ليس وسيلة لتجاوز عمق نتائج Google. تشير الوثائق إلى أن المتاح فعليًا بضع
  مئات من النتائج، ولا يحاول العرض تجاوز ذلك.
- ليس تبعية إنتاجية. تعامله كمرجع للقراءة، وانسخ منه ما تتحقق منه مقابل
  الوثائق الرسمية الحالية.

## المتطلبات

- Python **3.9 أو أحدث**. يشغّل CI الاختبارات على 3.9 و3.10 و3.11 و3.12
  و3.13 و3.14، فالنطاق مُختبَر فعليًا لا مجرد ادعاء.
- لا حزم خارجية، ولا خطوة بناء، ولا حاجة إلى بيئة افتراضية.
- للاستدعاءات الحقيقية فقط: حساب SerpApi ومفتاح API.

## البدء السريع: التشغيل دون مفتاح API

يتضمن المستودع خادم محاكاة محليًا وبيانات استجابة ثابتة (fixtures)، لذلك
يعمل مسار العميل كاملًا (بناء الطلب، والتنقّل بين الصفحات، وتحليل الاستجابة، ومعالجة
الأخطاء) دون اتصال بالشبكة.

<div dir="ltr" align="left">

```bash
git clone https://github.com/Sifr-Dev/SerpApi-Tutorial.git
cd SerpApi-Tutorial
python3 -m serpapi_demo --mock "coffee" --hl en --gl us --pages 3
```

</div>

هذه مخرجات حقيقية للأمر نفسه على Python 3.14.10 مقابل البيانات المرفقة. العناوين
والمقتطفات اصطناعية، والروابط تشير إلى `example.com`:

<div dir="ltr" align="left">

```text
SerpApi Google Search · independent demonstration
Not an official SerpApi SDK. Official docs: https://serpapi.com/search-api
Mode: offline mock with synthetic fixtures (no network calls)

Page 1 · start=0 · status=Success · 10 organic result(s)
  1. Coffee - Wikipedia
     https://example.com/coffee/wikipedia
     Coffee is a brewed beverage prepared from roasted coffee beans, the seeds of berries from certain Coffea species.
  2. How to brew coffee at home
     https://example.com/coffee/brewing-guide
     A step-by-step guide to grind size, water temperature and brew ratio for filter coffee.
  3. Coffee bean varieties explained
     https://example.com/coffee/bean-varieties
     Arabica and robusta differ in flavour, caffeine content and the climate they grow in.
  4. Espresso vs. filter coffee
     https://example.com/coffee/espresso-vs-filter
     Both start with ground coffee; pressure, grind and contact time produce very different cups.
  5. A short history of coffee
     https://example.com/coffee/history
     From Ethiopian highlands to Ottoman coffee houses and the modern specialty movement.
  6. Coffee storage: keep it fresh
     https://example.com/coffee/storage
     Air, light, heat and moisture are the four things to keep away from roasted beans.
  7. Grind size chart
     https://example.com/coffee/grind-size
     Match the grind to the brewer: coarse for French press, medium for drip, fine for espresso.
  8. Coffee and water quality
     https://example.com/coffee/water-quality
     Mineral content changes extraction; very soft or heavily chlorinated water flattens flavour.
  9. Cold brew basics
     https://example.com/coffee/cold-brew
     Time replaces heat: steep coarse grounds in cold water for 12 to 18 hours, then filter.
  10. Decaffeination methods
     https://example.com/coffee/decaf
     Solvent, CO2 and water-process decaffeination remove caffeine before roasting.

Page 2 · start=10 · status=Success · 10 organic result(s)
  11. Coffee cupping: how to taste
     https://example.com/coffee/cupping
     Cupping is a standardised way to compare aroma, acidity, body and aftertaste.
  12. Milk and coffee pairings
     https://example.com/coffee/milk
     Steamed, textured microfoam behaves differently from cold milk in espresso drinks.
  13. Roast profiles and flavour
     https://example.com/coffee/roast-profiles
     Lighter roasts keep origin character; darker roasts add caramel and smoky notes.
  14. Single origin or blend?
     https://example.com/coffee/single-origin-blend
     Single origins highlight a place; blends aim for balance and consistency.
  15. Coffee equipment for beginners
     https://example.com/coffee/equipment
     A grinder matters more than the brewer: consistent particles make repeatable cups.
  16. Caffeine content by drink
     https://example.com/coffee/caffeine
     Espresso, drip and cold brew differ in serving size as well as concentration.
  17. Water temperature and extraction
     https://example.com/coffee/temperature
     Most filter recipes sit between 90 and 96 degrees Celsius; hotter is not always better.
  18. Recycling coffee grounds
     https://example.com/coffee/grounds-reuse
     Used grounds can be composted or used as a mild abrasive around the home.
  19. Coffee in the office
     https://example.com/coffee/office
     Batch brewing, cleaning routines and a simple grinder keep workplace coffee drinkable.
  20. Understanding acidity
     https://example.com/coffee/acidity
     Bright acidity is a flavour sensation, not the same thing as a low pH.

Page 3 · start=20 · status=Success · 3 organic result(s)
  21. Coffee glossary
     https://example.com/coffee/glossary
     Common terms from extraction and body to crema and channeling, defined briefly.
  22. Buying beans: a checklist
     https://example.com/coffee/buying-checklist
     Check the roast date, origin information and whether the bag lists a process.
  23. Troubleshooting bitter coffee
     https://example.com/coffee/bitter
     Over-extraction, water that is too hot and an uneven grind are common causes.

Done: 3 page(s), 23 organic result(s), 23 unique link(s).
```

</div>

المخرجات العربية نفسها عبر المسار نفسه:

<div dir="ltr" align="left">

```bash
python3 -m serpapi_demo --mock "قهوة" --hl ar --gl sa --pages 5
```

```text
SerpApi Google Search · independent demonstration
Not an official SerpApi SDK. Official docs: https://serpapi.com/search-api
Mode: offline mock with synthetic fixtures (no network calls)

Page 1 · start=0 · status=Success · 10 organic result(s)
  1. القهوة - ويكيبيديا
     https://example.com/ar/coffee/wikipedia
     القهوة مشروب يُحضَّر من حبوب البن المحمّصة، وهي بذور ثمار نبات البن.
  2. دليل تحضير القهوة في المنزل
     https://example.com/ar/coffee/brewing-guide
     خطوات عملية لضبط درجة الطحن وحرارة الماء ونسبة القهوة إلى الماء.
  3. أنواع حبوب البن
     https://example.com/ar/coffee/bean-varieties
     تختلف الأرابيكا والروبستا في النكهة ونسبة الكافيين والمناخ المناسب للزراعة.
  4. الإسبريسو والقهوة المقطّرة
     https://example.com/ar/coffee/espresso-vs-filter
     كلتاهما تبدأ من البن المطحون، لكن الضغط والطحن وزمن التلامس تصنع كوبين مختلفين.
  5. حفظ القهوة طازجة
     https://example.com/ar/coffee/storage
     الهواء والضوء والحرارة والرطوبة أربعة عوامل يجب إبعادها عن الحبوب المحمّصة.
  6. جدول درجات الطحن
     https://example.com/ar/coffee/grind-size
     اختر الطحن الخشن للفرنش برس، والمتوسط للقهوة المقطّرة، والناعم للإسبريسو.
  7. جودة الماء في تحضير القهوة
     https://example.com/ar/coffee/water-quality
     تؤثر المعادن الذائبة في الاستخلاص، وقد تُضعف الماء العذب جدًا النكهة.
  8. القهوة الباردة
     https://example.com/ar/coffee/cold-brew
     ينوب الوقت عن الحرارة: انقع طحنًا خشنًا في ماء بارد من 12 إلى 18 ساعة ثم صفِّه.
  9. طرق إزالة الكافيين
     https://example.com/ar/coffee/decaf
     تُزال الكافيين بالمذيبات أو ثاني أكسيد الكربون أو الماء قبل التحميص.
  10. تذوّق القهوة
     https://example.com/ar/coffee/cupping
     التذوّق طريقة موحّدة لمقارنة الرائحة والحموضة والقوام والمذاق المتبقي.

Page 2 · start=10 · status=Success · 3 organic result(s)
  11. درجات التحميص والنكهة
     https://example.com/ar/coffee/roast-profiles
     التحميص الفاتح يحافظ على طابع الأصل، والغامق يضيف نكهات الكراميل والدخان.
  12. معدات القهوة للمبتدئين
     https://example.com/ar/coffee/equipment
     المطحنة أهم من أداة التحضير، لأن انتظام الجزيئات يجعل النتيجة قابلة للتكرار.
  13. نسبة الكافيين في المشروبات
     https://example.com/ar/coffee/caffeine
     تختلف الإسبريسو والقهوة المقطّرة والباردة في حجم الحصة وتركيز الكافيين.

Done: 2 page(s), 13 organic result(s), 13 unique link(s).
```

</div>

يتوقف التشغيل العربي بعد صفحتين لأن الصفحة الثانية لا تحمل
`serpapi_pagination.next`، فيبلغ 13 نتيجة عضوية و13 رابطًا فريدًا.

رمز الخروج `0` يعني نجاح جمع الصفحات المطلوبة. فشل API موثّق يعيد `1`، وخطأ
إعداد محلي يعيد `2`.

## الاستخدام بمفتاح حقيقي

المسار دون اتصال هو الافتراضي ولا يحتاج مفتاحًا. لإرسال طلب حقيقي، صدّر المفتاح
وشغّل الأمر دون `--mock`:

<div dir="ltr" align="left">

```bash
export SERPAPI_API_KEY="your_serpapi_api_key_here"
python3 -m serpapi_demo "coffee" --hl en --gl us
```

</div>

ما الذي يحدث:

1. يقرأ `SERPAPI_API_KEY` وقت التشغيل، أو يأخذ `--api-key` بديلًا عنه.
2. يبني `GET https://serpapi.com/search` مع `engine=google` و`q` و`hl` و`gl`
   و`device` والمفتاح في `api_key`.
3. يرسل طلبًا واحدًا لكل صفحة عبر `urllib.request`.
4. يفحص حالة HTTP ثم `search_metadata.status` ثم يطبع النتائج العضوية.

كل طلب غير مخزّن يستهلك من حصة الخطة. توثّق SerpApi أن الطلبات المتطابقة تبقى
مجانية لمدة ساعة عبر ذاكرتها المؤقتة، ولهذا يكون `no_cache` معطلًا افتراضيًا.
افحص الرابط المخفي قبل صرف الحصة:

<div dir="ltr" align="left">

```bash
python3 -m serpapi_demo "coffee" --hl en --gl us --dry-run
```

</div>

لا يكتب هذا العرض المفتاح على القرص، ولا يضمّه إلى رسائل الاستثناءات، ويطبع
`api_key=REDACTED` في وضع التشغيل الجاف ومخرجات JSON. ملف `.env` مستثنى من
git، لكن العرض لا يحمّله تلقائيًا؛ حمّله بنفسك إن رغبت:

<div dir="ltr" align="left">

```bash
set -a; . ./.env; set +a
```

</div>

لا ينفّذ هذا الدليل طلبًا حقيقيًا، ولا تفعل ذلك الاختبارات ولا CI. هناك تشغيل
حقيقي مسجّل بتاريخ 2025-01-06 في [VALIDATION.md](VALIDATION.md)، وهو سجل وليس
خطوة قابلة للتكرار.

## الإعدادات

### متغيّر البيئة

| المتغيّر | مطلوب | الغرض |
| --- | --- | --- |
| `SERPAPI_API_KEY` | للاستدعاءات الحقيقية | مفتاح SerpApi الخاص. يُقرأ وقت التشغيل، ولا يكتبه هذا العرض على القرص. |

<div dir="ltr" align="left">

```bash
export SERPAPI_API_KEY="your_serpapi_api_key_here"
```

</div>

يوجد `.env.example` كقالب، لكن هذا العرض **لا يعتمد على dotenv** ولا يحمّل
`.env` تلقائيًا. حمّله بنفسك إن رغبت:

<div dir="ltr" align="left">

```bash
set -a; . ./.env; set +a
```

</div>

ملف `.env` مستثنى من git.

### خيارات سطر الأوامر

| الخيار | الافتراضي | المعنى |
| --- | --- | --- |
| `query` (موضعي) | لا ينطبق | يُرسل كـ `q`، إلزامي ويجب ألا يكون فارغًا. |
| `--api-key` | `$SERPAPI_API_KEY` | يتجاوز متغيّر البيئة. |
| `--hl` | يُحذف | رمز لغة Google، مثل `en` أو `en-gb` أو `ar`. |
| `--gl` | يُحذف | رمز دولة Google، مثل `us` أو `uk` أو `sa`. |
| `--location` | يُحذف | موقع بصيغة موحّدة، مثل `"Austin,Texas,United States"`. |
| `--start` | `0` | إزاحة النتائج، ويجب أن تكون من مضاعفات 10. |
| `--pages` | `1` | الحد الأقصى لعدد الصفحات المطلوبة. |
| `--device` | `desktop` | `desktop` أو `tablet` أو `mobile`. |
| `--google-domain` | يُحذف | معامل `google_domain`، مثل `google.com`. |
| `--no-cache` | معطّل | يرسل `no_cache=true`. |
| `--timeout` | `20` | مهلة الاتصال بالثواني. |
| `--retries` | `0` | عدد محاولات إعادة الطلب لحالات `429` و`5xx` وأخطاء النقل. |
| `--dry-run` | معطّل | يطبع رابط الطلب مع إخفاء المفتاح دون أي اتصال HTTP. |
| `--mock` | معطّل | يستخدم خادم المحاكاة والبيانات المرفقة. |
| `--json` | معطّل | يطبع الاستجابات المجمّعة كمستند JSON واحد. |
| `--endpoint` | `https://serpapi.com/search` | متقدّم: تجاوز نقطة النهاية لبروكسي/وسيط (proxy) أو خادم محلي. |

## عقد الطلب

يرسل العرض نقطة نهاية واحدة موثّقة:

<div dir="ltr" align="left">

```text
GET https://serpapi.com/search?engine=google&q=coffee&api_key=...
```

</div>

| المعامل | في هذا العرض | السلوك الموثّق |
| --- | --- | --- |
| `q` | وسيط موضعي إلزامي | الاستعلام، ويقبل صيغة بحث Google المعتادة مثل `site:` و`inurl:`. |
| `engine` | دائمًا `google` | يحدد محرك Google، و`google` هو الافتراضي الموثّق. |
| `hl` | اختياري عبر `--hl` | رمز لغة من حرفين أو ثلاثة، ويمكن إضافة منطقة مثل `en-gb`. |
| `gl` | اختياري عبر `--gl` | رمز دولة من حرفين لسياق البحث مثل `us` أو `uk` أو `fr`. |
| `location` | اختياري عبر `--location` | يُفضّل الاسم الموحّد على مستوى المدينة، ولا يجوز جمعه مع `uule` أو `lat` أو `lon`. |
| `start` | اختياري عبر `--start` | إزاحة النتائج: `0` الصفحة الأولى، `10` الثانية، `20` الثالثة. |
| `device` | عبر `--device`، الافتراضي `desktop` | `desktop` أو `tablet` أو `mobile`. |
| `google_domain` | اختياري عبر `--google-domain` | نطاق Google، والافتراضي لدى SerpApi هو `google.com`. |
| `no_cache` | عبر `--no-cache` | القيمة `true` تتجاوز النتيجة المُخزَّنة مؤقتًا لمدة ساعة عند تطابق المعاملات. |
| `api_key` | متغيّر البيئة أو `--api-key` | المفتاح الخاص، ويطلبه SerpApi. |

يُظهر وضع التشغيل الجاف (dry-run) الرابط الدقيق دون كشف المفتاح:

<div dir="ltr" align="left">

```bash
python3 -m serpapi_demo "coffee" \
  --hl en --gl us --location "Austin,Texas,United States" \
  --start 10 --dry-run
```

</div>

<div dir="ltr" align="left">

```text
Dry run · no HTTP request was made.
GET https://serpapi.com/search?engine=google&q=coffee&hl=en&gl=us&location=Austin%2CTexas%2CUnited+States&device=desktop&start=10&api_key=REDACTED
```

</div>

## الاستخدام

### بحث عربي موجّه جغرافيًا

<div dir="ltr" align="left">

```bash
python3 -m serpapi_demo "قهوة" --hl ar --gl sa --pages 2
```

</div>

يغيّر `hl` لغة الواجهة والنتائج، ويحدد `gl` سياق الدولة. يُرمّز
`urllib.parse` الاستعلامات العربية بترميز URL بالنسبة المئوية (percent-encoding)،
ولا يبني العميل سلسلة
الاستعلام يدويًا.

يوجد مسار عربي كامل خطوة بخطوة (الفرق بين `hl` و`gl`، و`location=Cairo,Egypt`،
وإخفاء المفتاح في وضع التشغيل الجاف، وخادم المحاكاة، والشكل الحقيقي، ومخرجات
JSON، ورموز الخروج) في
[`examples/arabic-walkthrough.md`](examples/arabic-walkthrough.md)، والتسجيل
الطرفي الحقيقي في
[`examples/arabic-walkthrough.txt`](examples/arabic-walkthrough.txt).

### موقع على مستوى المدينة

<div dir="ltr" align="left">

```bash
python3 -m serpapi_demo "coffee" \
  --location "Austin,Texas,United States" --gl us --hl en
```

</div>

توصي الوثائق بحل الأسماء عبر
[Locations API](https://serpapi.com/locations-api)، التي تعيد
`canonical_name` مناسبًا لمعامل `location`. وتوصي SerpApi أيضًا بقرن
`location` مع `gl` للحصول على تصفية متسقة حسب الدولة.

### تصفّح صفحات النتائج

<div dir="ltr" align="left">

```bash
python3 -m serpapi_demo "coffee" --pages 3            # الصفحات 1-3 (start=0,10,20)
python3 -m serpapi_demo "coffee" --start 20 --pages 2 # الصفحات 3-4 (start=20,30)
```

</div>

يجب أن تكون `--start` من مضاعفات 10؛ وأي قيمة أخرى تُرفض محليًا كخطأ إعداد
بدل إرسال إزاحة غير موثّقة.

### مخرجات JSON لاستخدامها في كود آخر

<div dir="ltr" align="left">

```bash
python3 -m serpapi_demo --mock "coffee" --json --pages 1 | python3 -m json.tool
```

</div>

يحتوي المستند على `query` و`request_url` مع إخفاء المفتاح و`mode` ومصفوفة
`pages`، حيث يحمل كل عنصر `start` والاستجابة المحللة `response`.

### من كود Python

يستدعي [`examples/quickstart.py`](examples/quickstart.py) المكتبة مباشرة. يستخدم
الواجهة الحقيقية عند ضبط `SERPAPI_API_KEY`، وخادم المحاكاة دون ذلك:

<div dir="ltr" align="left">

```bash
python3 examples/quickstart.py
```

</div>

<div dir="ltr" align="left">

```python
from serpapi_demo.client import SearchConfig, SerpApiClient

client = SerpApiClient(SearchConfig(api_key="...", hl="en", gl="us"))
for start, payload in client.paginate("coffee", pages=2):
    for result in payload["organic_results"]:
        print(result["position"], result["title"])
```

</div>

## التعامل مع الاستجابة

يقرأ العميل الحقول التي تظهر في أمثلة الاستجابة الرسمية فقط:

| الحقل | الاستخدام |
| --- | --- |
| `search_metadata.status` | إحدى القيم `Success` أو `Processing` أو `Queued` أو `Error`؛ و`Error` يرفع `SearchFailedError`. |
| `search_information.organic_results_state` | للتشخيص فقط؛ القيمة `Fully empty` تفسر الصفحة الفارغة. |
| `organic_results[].position` | ترتيب النتيجة المعروض. |
| `organic_results[].title` | عنوان النتيجة المطبوع. |
| `organic_results[].link` | رابط النتيجة، ويُستخدم أيضًا لإزالة التكرار. |
| `organic_results[].snippet` | نص معاينة قصير. |
| `serpapi_pagination.next` | وجوده يعني وجود صفحة تالية. |
| `error` في المستوى الأعلى | رسالة مفهومة للقارئ، وتظهر أيضًا مع `Success` حين تكون النتائج صفرًا. |

استجابة اصطناعية مختصرة تطابق الشكل الموثّق (وليست بيانات حقيقية):

<div dir="ltr" align="left">

```json
{
  "search_metadata": { "id": "demo-en-page-1", "status": "Success" },
  "search_information": {
    "query_displayed": "coffee",
    "total_results": 3140000000,
    "organic_results_state": "Results for exact spelling"
  },
  "organic_results": [
    {
      "position": 1,
      "title": "Coffee - Wikipedia",
      "link": "https://example.com/coffee/wikipedia",
      "displayed_link": "example.com › coffee › wikipedia",
      "snippet": "Coffee is a brewed beverage prepared from roasted coffee beans...",
      "source": "Wikipedia"
    }
  ],
  "serpapi_pagination": {
    "current": 1,
    "next": "https://serpapi.com/search.json?engine=google&q=coffee&hl=en&start=10"
  }
}
```

</div>

## تصفّح صفحات النتائج (pagination)

- يتقدّم العرض بمقدار 10 في `start` لكل صفحة، مطابقًا للإزاحات الموثّقة.
- يتوقف مبكرًا عندما لا تحتوي الصفحة على نتائج عضوية أو عندما يغيب
  `serpapi_pagination.next`.
- يعيد SerpApi أيضًا روابط `serpapi_pagination.next` و`previous` تحافظ على
  المعاملات الأصلية، واتباعها استراتيجية صحيحة أيضًا. لكن هذا العرض يعيد
  بناء الطلبات كي يتمكن من إخفاء المفتاح وإبقاء المعاملات صريحة.
- عمق النتائج يتحكم به Google: تشير الوثائق إلى أن المتاح فعليًا بضع مئات من
  النتائج (نحو 450 في مثالهم) حتى لو أعلن Google عن مليارات النتائج. لا يحاول
  العرض تجاوز هذا الحد.
- عندما يحذف Google نتائج متشابهة، قد تتضمن الاستجابة
  `omitted_results_notice` مع رابط يعيد البحث باستخدام `filter=0`. لا يتبع
  هذا العرض ذلك الرابط تلقائيًا.

## معالجة الأخطاء

الحالات ومعانيها في الجدول أدناه مأخوذة من الصفحة العامة
[Status and Error Codes](https://serpapi.com/api-status-and-error-codes).

| الحالة | المعنى الموثّق | سلوك العرض |
| --- | --- | --- |
| `200` | OK | تُحلّل الاستجابة ثم يُفحص `search_metadata.status`. |
| `400` | طلب غير صالح، وقد يكون معامل مطلوب لم يُرسل | `SerpApiError(status=400)`، وإعادة المحاولة بلا فائدة. |
| `401` | لا يوجد مفتاح API صالح | `SerpApiError(status=401)` مع إشارة إلى صفحة إدارة المفتاح. |
| `403` | الحساب لا يملك الصلاحية، وغالبًا محذوف | `SerpApiError(status=403)`. |
| `404` | المورد غير موجود | `SerpApiError(status=404)`. |
| `410` | انتهت صلاحية البحث وحُذف من الأرشيف | `SerpApiError(status=410)`. |
| `429` | تجاوز حد الطلبات في الساعة **أو** نفاد عمليات البحث في الحساب | `SerpApiError(status=429)`، وتُعاد المحاولة فقط عند ضبط `--retries`. |
| `500`, `503` | خطأ من جهة SerpApi | تُعاد المحاولة بتأخير أُسّي متزايد عند ضبط `--retries`، ثم يُرفع الخطأ. |

قواعد إضافية:

- **استجابة `200` مع `search_metadata.status == "Error"`** ترفع
  `SearchFailedError`، والرسالة الموثّقة في المثال هي
  `We couldn't get valid results for this search. Please try again later.`
- **استجابة `200` مع `status == "Success"` بلا نتائج عضوية** ليست فشلًا.
  تنص الوثائق على أن النتائج الفارغة تبقى بحثًا ناجحًا، وقد تتضمن الرسالة
  `Google hasn't returned any results for this query.` وتطبعها الأداة
  كملاحظة.
- **إعادة المحاولة اختيارية** (`--retries N`، والافتراضي `0`). يعيد العميل
  المحاولة لحالات `429` و`500` و`503` وأخطاء النقل بتأخير
  أُسّي متزايد (1s ثم 2s ثم 4s… بحد أقصى 20s)، ويحترم ترويسة `Retry-After` إذا
  كانت رقمية. ولا يعيد المحاولة أبدًا لأخطاء `4xx` الحتمية.
- **الحالة `429` غامضة**: قد تعني «أبطئ» أو «نفدت الحصة». إعادة المحاولة لا
  تصلح خطة منتهية، لذلك يبقي العرض إعادة المحاولة معطلة افتراضيًا بدل استهلاك
  مزيد من الحصة بصمت.
- تستخدم أجسام الأخطاء الشكل الموثّق ذا الحقل الواحد: `{"error": "..."}`.
- لا يظهر مفتاح API في رسائل الاستثناءات ولا في مخرجات الأداة ولا في الرابط
  المخفي. تُبنى الروابط الحقيقية داخل نداء الطلب فقط.

لتوضيح مسارات الفشل دون اتصال:

<div dir="ltr" align="left">

```bash
python3 -m serpapi_demo --mock "demo-error-429"          # يخرج 1 مع جسم 429 الموثّق
python3 -m serpapi_demo --mock "demo-error-500" --retries 2
python3 -m serpapi_demo --mock "demo-search-error"       # HTTP 200 مع status=Error
python3 -m serpapi_demo --mock "demo-empty"              # HTTP 200 بلا نتائج
```

</div>

## الاختبارات

<div dir="ltr" align="left">

```bash
python3 -m unittest discover -s tests -t . -v
```

</div>

تغطي 32 اختبارًا بناء الرابط والترميز، والتحقق من المعاملات، وإخفاء المفتاح،
وشروط إيقاف تصفّح صفحات النتائج، والنتائج العربية، وأجسام الأخطاء الموثّقة `400` و`401`
و`403` و`404` و`410` و`429` و`500`، وحالة `200` مع `status=Error`، والاستجابات الفارغة التي تُعدّ ناجحة،
وعدد محاولات الإعادة، والتعافي من خطأ مؤقت، وأخطاء النقل، ورموز خروج الأداة
ومخرجات JSON. كل ذلك يعمل دون اتصال. أما تفاصيل التتبع مع الوثائق وسجل الأوامر
والقيود المعروفة، فموثّقة في [VALIDATION.md](VALIDATION.md).

## سيناريوهات خادم المحاكاة

يشغّل `--mock` خادم HTTP محليًا على `127.0.0.1` بمنفذ عشوائي، ويقبل المفتاح
الرمزي `demo-key` تلقائيًا. البيانات مكتوبة يدويًا واصطناعية؛ الغرض منها
اختبار الحقول والحالات الموثّقة، لا محاكاة الترتيب الحقيقي.

| الاستعلام | الاستجابة |
| --- | --- |
| أي استعلام عادي (`coffee` أو `قهوة`) | `200` مع 3 صفحات إنجليزية أو صفحتين عربيتين |
| `demo-empty` | `200` مع `status=Success` و`organic_results=[]` ورسالة النتائج الفارغة الموثّقة |
| `demo-search-error` | `200` مع `search_metadata.status=Error` |
| `demo-error-400` | `400` مع `Missing query \`q\` parameter.` |
| `demo-error-401` | `401` مع رسالة المفتاح غير الصالح |
| `demo-error-403` | `403` مع رسالة صلاحيات موسومة بأنها من المحاكاة |
| `demo-error-404` | `404` مع رسالة مورد غير موجود من المحاكاة |
| `demo-error-410` | `410` مع رسالة بحث منتهي من المحاكاة |
| `demo-error-429` | `429` مع `Your account has run out of searches.` |
| `demo-error-500` | `500` مع خطأ خادم موسوم بأنه من المحاكاة |
| `demo-flaky` | النداء الأول `500` ثم ينجح التالي (لتوضيح إعادة المحاولة) |
| إزاحة `start` غير معروفة | `200` مع نتائج فارغة ناجحة |

المحرك الوحيد المنفذ هو `engine=google`. وكل رسالة خاصة بالمحاكاة تبدأ
بـ `Mock server:` كي لا تُفهم على أنها استجابة رسمية من SerpApi.

يعيد خادم المحاكاة المجموعة نفسها من البيانات مهما كانت `device` أو
`google_domain` أو `no_cache`؛ فهو يسجّل هذه المعاملات وتتحقق منها الاختبارات،
لكنها لا تغيّر جسم الاستجابة. أما استجابة SerpApi الحقيقية فتحمل بيانات نتائج
حقيقية و`search_metadata.id` وحقول توقيت وروابط تصفّح لا تحاكيها البيانات
المرفقة.

## بنية المشروع

<div dir="ltr" align="left">

```text
SerpApi-Tutorial/
├── README.md                      # النسخة الإنجليزية
├── README.ar.md                   # هذا الملف
├── VALIDATION.md                  # ما تم التحقق منه والأوامر المنفذة ومخرجاتها
├── LICENSE                        # MIT
├── .env.example                   # قالب مفتاح وهمي
├── .github/workflows/ci.yml       # تكامل مستمر دون اتصال على Python 3.9-3.14
├── examples/
│   ├── quickstart.py              # مثال على استخدام المكتبة
│   ├── arabic-walkthrough.md      # مسار عربي عبر hl وgl وlocation
│   └── arabic-walkthrough.txt     # تسجيل طرفي لذلك المسار
├── serpapi_demo/
│   ├── __init__.py
│   ├── __main__.py                # python3 -m serpapi_demo
│   ├── cli.py                     # تحليل الوسائط وعرض النتائج
│   ├── client.py                  # بناء الرابط وHTTP وتصفّح صفحات النتائج وإعادة المحاولة
│   ├── errors.py                  # ربط حالات HTTP الموثّقة بالاستثناءات
│   ├── mock_server.py             # خادم المحاكاة المحلي
│   └── fixtures/                  # مستندات استجابة اصطناعية
└── tests/
    ├── test_client.py             # اختبارات وحدات
    ├── test_client_integration.py
    └── test_cli.py
```

</div>

## القيود

- يستهدف العرض محرك **Google Search** فقط. للمحركات الأخرى معاملاتها الخاصة
  وهي خارج النطاق.
- خادم المحاكاة ليس محاكيًا لـ Google ولا لترتيب SerpApi. يعيد مستندات
  اصطناعية ثابتة ومجموعة صغيرة من الأخطاء الموثّقة.
- روابط النتائج في البيانات تستخدم `example.com` عمدًا، والبيانات اصطناعية.
  ولا يُحفظ أي مفتاح داخل المستودع.
- الاستدعاءات الحقيقية تستهلك عمليات بحث من الخطة؛ والطلبات المتطابقة
  المُخزَّنة مؤقتًا مجانية وفق الوثائق، ولهذا يكون `no_cache` معطلًا افتراضيًا.
- قد تغيّر SerpApi المعاملات وحقول الاستجابة. راجع الوثائق الرسمية قبل
  الاستخدام الإنتاجي.
- عمق تصفّح صفحات النتائج محدود من Google، وليس من هذا العميل.
- `--endpoint` خيار متقدم لبروكسي/وسيط (proxy) أو للمحاكاة المحلية، وهو مخفي من
  `--help` لتجنب الإيحاء بنقاط نهاية إنتاجية بديلة.

## الوثائق الرسمية

- مرجع Google Search API: <https://serpapi.com/search-api>
- الحالات ورموز الأخطاء: <https://serpapi.com/api-status-and-error-codes>
- تصفّح صفحات النتائج: <https://serpapi.com/pagination>
- Locations API: <https://serpapi.com/locations-api>
- دول Google المدعومة (`gl`): <https://serpapi.com/google-countries>
- لغات Google المدعومة (`hl`): <https://serpapi.com/google-languages>
- الخطط والحصص: <https://serpapi.com/plan>
- إدارة مفتاح API: <https://serpapi.com/manage-api-key>

---

<p align="center"><picture><source media="(prefers-color-scheme: light)" srcset="assets/brand/lockup-horizontal-light.svg"><img src="assets/brand/lockup-horizontal-dark.svg" alt="Sifr" width="240"></picture><br><sub><a href="https://sifr.is-a.dev/p/serpapi-tutorial/">SerpApi</a> · part of <a href="https://sifr.is-a.dev">Sifr</a> · <a href="assets/brand/README.md">Brand assets</a></sub></p>

## الترخيص

MIT. راجع [LICENSE](LICENSE).

يُقدَّم هذا العمل كما هو لأغراض التقييم والعرض، دون أي ضمان. هذا المستودع
مستقل عن SerpApi وليس تكاملًا رسميًا.

</div>

