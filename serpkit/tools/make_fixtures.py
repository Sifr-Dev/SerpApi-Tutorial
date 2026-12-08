"""Build the recorded fixtures. They model the documented SerpApi response shapes;
no live call produced them (there is no API key in this repository)."""
import json, os, pathlib

root = pathlib.Path(__file__).resolve().parent.parent
fx = root / "fixtures"

COFFEE = [
    ("Best coffee in Auckland: 21 cafes worth the walk", "https://example.co.nz/auckland/best-coffee",
     "From K Road roasters to Ponsonby espresso bars, the spots locals actually queue for."),
    ("Auckland coffee guide 2026", "https://example.org/auckland-coffee-guide",
     "A neighbourhood by neighbourhood look at who is roasting what this year."),
    ("Specialty roasters in Tāmaki Makaurau", "https://example.net/nz/specialty-roasters",
     "Nine roasters, their flagship beans, and where to drink them."),
    ("The flat white, explained", "https://example.com/flat-white",
     "Why the Antipodean standard differs from a latte, and where to find a good one."),
    ("Karangahape Road cafe crawl", "https://example.co.nz/k-road-cafes",
     "Six cafes in 900 metres, ranked by filter quality."),
    ("Ponsonby brunch and coffee map", "https://example.org/ponsonby-brunch",
     "A map of the strip with opening hours and whether they take bookings."),
    ("Auckland's best espresso bars", "https://example.net/auckland-espresso",
     "Short, sharp, standing room only."),
    ("Coffee festivals and cuppings this season", "https://example.com/nz-coffee-events",
     "Dates, venues and whether you need a ticket."),
    ("How Auckland roasters source green beans", "https://example.co.nz/green-beans",
     "Direct trade, importers, and what the price of a kilo looks like in 2026."),
    ("Home espresso setups for small kitchens", "https://example.org/home-espresso-nz",
     "What fits under a standard Auckland bench, with prices in NZD."),
    ("Waiheke Island coffee and ferry timing", "https://example.net/waiheke-coffee",
     "Two roasters on the island and the ferries that get you there before nine."),
    ("Decaf that does not taste like decaf", "https://example.com/decaf-nz",
     "Sugarcane process, water process, and three bags worth buying."),
    ("Barista courses in Auckland", "https://example.co.nz/barista-courses",
     "Six providers, hours, cost, and what a certificate is worth to employers."),
    ("Milk, alt milk and the flat white", "https://example.org/alt-milk-nz",
     "Which brands steam well and which split."),
    ("Coffee gear shops that will service a machine", "https://example.net/gear-service",
     "Service turnaround times reported by four shops."),
    ("A short history of the Auckland espresso scene", "https://example.com/akl-espresso-history",
     "From the first lever machine to the third wave."),
    ("Newmarket office coffee, ranked by staff", "https://example.co.nz/newmarket-office-coffee",
     "An unscientific survey of 12 offices."),
    ("Cold brew around the city", "https://example.org/cold-brew-akl",
     "Where it is made in house and where it is bought in."),
    ("What a kilo of beans costs in Auckland", "https://example.net/bean-prices-nz",
     "Price per kilo across 18 roasters, collected in one week."),
    ("Coffee subscriptions that ship within NZ", "https://example.com/nz-coffee-subs",
     "Five subscriptions, shipping costs and cancellation terms."),
]

ARABIC = [
    ("أفضل ١٠ مقاهي في القاهرة", "https://example.com/ar/cairo-cafes",
     "دليل مختصر لأفضل المقاهي في وسط البلد والزمالك، مع أسعار تقريبية."),
    ("كيف تختار حبوب القهوة", "https://example.org/ar/coffee-beans",
     "الفرق بين التحميص الفاتح والغامق وأثره على الطعم."),
    ("القهوة التركية: الطريقة الأصلية", "https://example.net/ar/turkish-coffee",
     "خطوات التحضير على الرمل، والمقادير الدقيقة."),
    ("مصادر تعلم الباريستا بالعربية", "https://example.com/ar/barista",
     "دورات مجانية ومدفوعة، وروابط لمحتوى مرئي."),
    ("أسعار ماكينات الإسبريسو في مصر", "https://example.org/ar/espresso-machines",
     "مقارنة بين ست ماكينات منزلية متاحة في السوق."),
]


def organic(items, start, per_page=10):
    out = []
    for i, (title, link, snippet) in enumerate(items[start:start + per_page], start=start + 1):
        out.append({
            "position": i,
            "title": title,
            "link": link,
            "displayed_link": link.split("//")[1].split("/")[0],
            "snippet": snippet,
            "snippet_highlighted_words": ["coffee"],
            "favicon": "https://serpapi.com/searches/6a1f2c/coffee.png",
        })
    return out


def page(query, items, start, per_page=10, engine="google", search_id="6a1f2c9d4e8b7a3c5d1e0f92"):
    total = len(items)
    md = {
        "id": search_id,
        "status": "Success",
        "json_endpoint": f"http://fixture.local/searches/{search_id}.json",
        "created_at": "2026-02-09 01:10:22 UTC",
        "processed_at": "2026-02-09 01:10:23 UTC",
        "google_url": "https://www.google.com/search?q=" + query.replace(" ", "+"),
        "raw_html_file": f"http://fixture.local/searches/{search_id}.html",
        "total_time_taken": 1.31,
    }
    params = {"engine": engine, "q": query, "start": start, "device": "desktop", "api_key": "test-key"}
    pagination = {"current": start // per_page + 1, "next": None, "previous": None, "other_pages": {}}
    if start + per_page < total:
        pagination["next"] = (f"http://fixture.local/search.json?engine={engine}&q={query.replace(' ', '+')}"
                              f"&start={start + per_page}&device=desktop&api_key=test-key")
    if start > 0:
        pagination["previous"] = (f"http://fixture.local/search.json?engine={engine}&q={query.replace(' ', '+')}"
                                  f"&start={start - per_page}&device=desktop&api_key=test-key")
    for p in range(1, (total + per_page - 1) // per_page + 1):
        if p != start // per_page + 1:
            pagination["other_pages"][str(p)] = (
                f"http://fixture.local/search.json?engine={engine}&q={query.replace(' ', '+')}"
                f"&start={(p - 1) * per_page}&device=desktop&api_key=test-key")
    return {
        "search_metadata": md,
        "search_parameters": params,
        "search_information": {
            "query_displayed": query,
            "total_results": 1840000,
            "time_taken_displayed": 0.44,
            "organic_results_state": "Results for exact spelling",
        },
        "organic_results": organic(items, start, per_page),
        "pagination": pagination,
    }


def write(rel, obj):
    p = fx / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


for start in (0, 10):
    write(f"google/coffee_auckland_start_{start}.json", page("coffee auckland", COFFEE, start))
write("google/cairo_cafes_start_0.json", page("مقاهي القاهرة", ARABIC, 0, per_page=5, search_id="6a1f2c9d4e8b7a3c5d1e0f93"))

write("errors/invalid_key.json", {"error": "Invalid API key. Your API key should be here: https://serpapi.com/manage-api-key"})
write("errors/missing_query.json", {"error": "Missing query `q` parameter."})
write("errors/unknown_engine.json", {"error": "Unsupported search engine: `bing_news`. Check the list of supported engines."})
write("errors/rate_limited.json", {"error": "Your account has run out of searches. Plan and usage: https://serpapi.com/account"})
write("errors/invalid_start.json", {"error": "Invalid `start` parameter. It must be a non negative multiple of 10."})
write("errors/search_id_not_found.json", {"error": "Search ID not found. It may have expired (search archives are kept for 31 days)."})

archive = page("coffee auckland", COFFEE, 0)
archive["search_metadata"]["id"] = "6a1f2c9d4e8b7a3c5d1e0f92"
write("archive/6a1f2c9d4e8b7a3c5d1e0f92.json", archive)

write("index.json", {
    "note": "Map from request to fixture file. Built by tools/make_fixtures.py.",
    "routes": {
        "search:google:coffee auckland:0": "google/coffee_auckland_start_0.json",
        "search:google:coffee auckland:10": "google/coffee_auckland_start_10.json",
        "search:google:مقاهي القاهرة:0": "google/cairo_cafes_start_0.json",
        "archive:6a1f2c9d4e8b7a3c5d1e0f92": "archive/6a1f2c9d4e8b7a3c5d1e0f92.json",
    },
})
print("fixtures written:", sum(1 for _ in fx.rglob("*.json")))

