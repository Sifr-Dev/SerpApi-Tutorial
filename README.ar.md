<div dir="rtl" align="right">

# SerpApi للبحث في Google — عرض تقني مستقل

مثال تكامل صغير وقابل للتشغيل مع **Google Search Engine Results API** من
SerpApi، مكتوب بلغة Python وباستخدام المكتبة القياسية فقط.

> **هذا عرض مستقل، وليس توثيقًا رسميًا من SerpApi.**
> المشروع غير تابع لـ SerpApi ولا معتمد منها ولا تديره، وليس حزمة تطوير
> رسمية (SDK). تمت مراجعة السلوك الموصوف هنا مقابل الوثائق العامة بتاريخ
> **29 نوفمبر 2026 (2026-11-29)**، وتبقى الصفحات الرسمية هي المرجع:
> [Google Search API](https://serpapi.com/search-api)،
> [الحالات ورموز الأخطاء](https://serpapi.com/api-status-and-error-codes)،
> [Pagination](https://serpapi.com/pagination).
> «SerpApi» و«Google» علامتان تجاريتان مملوكتان لأصحابهما.

**النسخة الإنجليزية:** [README.md](README.md)

---

## المحتويات

- ما الذي يوضحه هذا المشروع
- المتطلبات
- البدء السريع: التشغيل دون مفتاح API
- الإعدادات
- عقد الطلب المُتحقَّق منه
- الاستخدام
- التعامل مع الاستجابة
- تصفّح صفحات النتائج (pagination)
- معالجة الأخطاء
- الاختبارات
- سيناريوهات خادم المحاكاة
- بنية المشروع
- الافتراضات والقيود
- التحقق المباشر (live verification)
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

## المتطلبات

- Python **3.9 أو أحدث** (اختُبر مع Python 3.14.10).
- لا حزم خارجية، ولا خطوة بناء، ولا حاجة إلى بيئة افتراضية.
- للاستدعاءات الحقيقية فقط: حساب SerpApi ومفتاح API.

## البدء السريع: التشغيل دون مفتاح API

يتضمن المستودع خادم محاكاة محليًا وبيانات استجابة ثابتة (fixtures)، لذلك
يعمل مسار العميل كاملًا — بناء الطلب، والتنقّل بين الصفحات، وتحليل الاستجابة، ومعالجة
الأخطاء — دون اتصال بالشبكة.

<div dir="ltr" align="left">

```bash
git clone https://github.com/Sifr-Dev/SerpApi-Tutorial.git
cd SerpApi-Tutorial
python3 -m serpapi_demo --mock "coffee" --hl en --gl us --pages 3
```

</div>

الشكل المتوقع للمخرجات (محتوى البيانات اصطناعي، والروابط تشير إلى
`example.com`):

<div dir="ltr" align="left">

```text
SerpApi Google Search — independent demonstration
Not an official SerpApi SDK. Official docs: https://serpapi.com/search-api
Mode: offline mock with synthetic fixtures (no network calls)

Page 1 · start=0 · status=Success · 10 organic result(s)
  1. Coffee — Wikipedia
     https://example.com/coffee/wikipedia
     Coffee is a brewed beverage prepared from roasted coffee beans, ...

Page 2 · start=10 · status=Success · 10 organic result(s)
  ...

Page 3 · start=20 · status=Success · 3 organic result(s)
  ...

Done: 3 page(s), 23 organic result(s), 23 unique link(s).
```

</div>

مخرجات عربية عبر المسار نفسه:

<div dir="ltr" align="left">

```bash
python3 -m serpapi_demo --mock "قهوة" --hl ar --gl sa --pages 5
```

</div>

رمز الخروج `0` يعني نجاح جمع الصفحات. فشل API موثّق يعيد `1`، وخطأ إعداد
محلي يعيد `2`.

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
| `query` (موضعي) | — | يُرسل كـ `q`، إلزامي ويجب ألا يكون فارغًا. |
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

## عقد الطلب المُتحقَّق منه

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
Dry run — no HTTP request was made.
GET https://serpapi.com/search?engine=google&q=coffee&hl=en&gl=us&location=Austin%2CTexas%2CUnited+States&device=desktop&start=10&api_key=REDACTED
```

</div>

## الاستخدام

### استعلام حقيقي مباشر

<div dir="ltr" align="left">

```bash
export SERPAPI_API_KEY="your_serpapi_api_key_here"
python3 -m serpapi_demo "coffee" --hl en --gl us
```

</div>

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

يوجد مسار عربي كامل خطوة بخطوة — الفرق بين `hl` و`gl`، و`location=Cairo,Egypt`،
وإخفاء المفتاح في وضع التشغيل الجاف (dry-run)، وخادم المحاكاة، والشكل الحقيقي،
ومخرجات JSON، ورموز الخروج — في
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
      "title": "Coffee — Wikipedia",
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

## بنية المشروع

<div dir="ltr" align="left">

```text
SerpApi-Tutorial/
├── README.md                      # النسخة الإنجليزية
├── README.ar.md                   # هذا الملف
├── VALIDATION.md                  # ما تم التحقق منه والأوامر المنفذة ومخرجاتها
├── LICENSE                        # MIT
├── .env.example                   # قالب مفتاح وهمي
├── .github/workflows/ci.yml       # تكامل مستمر دون اتصال على Python 3.12/3.14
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

## الافتراضات والقيود

- يستهدف العرض محرك **Google Search** فقط. للمحركات الأخرى معاملاتها الخاصة
  وهي خارج النطاق.
- خادم المحاكاة ليس محاكيًا لـ Google ولا لترتيب SerpApi. يعيد مستندات
  اصطناعية ثابتة ومجموعة صغيرة من الأخطاء الموثّقة.
- روابط النتائج في البيانات تستخدم `example.com` عمدًا. لم تُسجَّل أي استجابة
  حقيقية أثناء كتابة البيانات الاصطناعية، ولم يُستخدم أي مفتاح API في تلك
  المرحلة؛ وقد تجاوز ذلك الاستدعاء الحقيقي الموثَّق في قسم
  [التحقق المباشر](#live-verification). ولا يُحفظ أي مفتاح داخل المستودع.
- الاستدعاءات الحقيقية تستهلك عمليات بحث من الخطة؛ والطلبات المتطابقة
  المُخزَّنة مؤقتًا مجانية وفق الوثائق، ولهذا يكون `no_cache` معطلًا افتراضيًا.
- قد تغيّر SerpApi المعاملات وحقول الاستجابة. لا يثبّت هذا العرض إصدارًا
  محددًا، ويجب إعادة مراجعته مقابل الوثائق الرسمية قبل الاستخدام الإنتاجي.
- عمق تصفّح صفحات النتائج محدود من Google، وليس من هذا العميل.
- `--endpoint` خيار متقدم لبروكسي/وسيط (proxy) أو للمحاكاة المحلية، وهو مخفي من
  `--help` لتجنب الإيحاء بنقاط نهاية إنتاجية بديلة.

<a id="live-verification"></a>

## Live verification / التحقق المباشر

أُجري استدعاء حقيقي إلى SerpApi في **2026-11-29** بمفتاح قدّمه صاحب المشروع.
المفتاح موجود فقط في ملف `.env` المستبعد من Git، ولا يُرفع إلى المستودع ولا
يُطبع في المخرجات ولا يُحفظ على القرص في أي ملف آخر.

<div dir="ltr" align="left">

```bash
set -a; . ./.env; set +a
python3 -m serpapi_demo "Arabic developer community Egypt" \
  --hl ar --gl eg --location "Cairo,Egypt" --pages 2 --json
```

</div>

المشاهدات:

- صفحتان عند الإزاحتين `start=0` و`start=10`، و`search_metadata.status` بقيمة
  `Success` في كلتيهما.
- 19 نتيجة عضوية و19 رابطًا فريدًا.
- `serpapi_pagination.next` موجود في الصفحتين، لذلك توقف `--pages 2` عند
  الصفحة الثانية كما طُلب.
- احتوى `request_url` المطبوع على `api_key=REDACTED`، ولم يحتوِ ملف مخرجات
  JSON على المفتاح.
- استدعاء مباشر إضافي بالمعاملات نفسها أعاد HTTP `200` مع `status=Success`
  و9 نتائج عضوية و8 مفاتيح في مستوى الاستجابة الأعلى.
- الاستجابة الحقيقية غير مرفوعة إلى المستودع لأنها تحتوي بيانات نتائج ومعرّفات
  بحث حقيقية. ويبقى خادم المحاكاة والاختبارات دون اتصال هو المسار الافتراضي
  القابل للتكرار؛ والاستدعاءات الحقيقية تستهلك من حصة الخطة، بينما الطلبات
  المتطابقة المخزَّنة مؤقتًا مجانية وفق الوثائق.

<div dir="ltr" align="left">

**In English:** the same call was executed on 2026-11-29 with an owner-provided
key (`--hl ar --gl eg --location 'Cairo,Egypt'`, query
"Arabic developer community Egypt", `--pages 2`). It returned 2 pages at
offsets `start=0` and `start=10`, `status=Success` on both, 19 organic results
and 19 unique links, and `serpapi_pagination.next` on both pages. The printed
`request_url` carried `api_key=REDACTED`, and the key was never written outside
the git-ignored `.env`. A separate direct request with the same parameters
returned HTTP `200`, `status=Success`, 9 organic results and 8 top-level
response keys. The offline mock and tests remain the default, reproducible path.

</div>

## الوثائق الرسمية

- مرجع Google Search API — <https://serpapi.com/search-api>
- الحالات ورموز الأخطاء — <https://serpapi.com/api-status-and-error-codes>
- تصفّح صفحات النتائج — <https://serpapi.com/pagination>
- Locations API — <https://serpapi.com/locations-api>
- دول Google المدعومة (`gl`) — <https://serpapi.com/google-countries>
- لغات Google المدعومة (`hl`) — <https://serpapi.com/google-languages>
- الخطط والحصص — <https://serpapi.com/plan>
- إدارة مفتاح API — <https://serpapi.com/manage-api-key>

---

يُقدَّم هذا العمل كما هو لأغراض التقييم والعرض، دون أي ضمان. هذا المستودع
مستقل عن SerpApi وليس تكاملًا رسميًا.

</div>
