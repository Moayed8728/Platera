"""Acquire only public development material with inspectable source and rights."""
import argparse
import hashlib
import html
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

AGENT = "PLATERA academic development (https://github.com/Moayed8728/Platera)"
COMMONS = "https://commons.wikimedia.org/w/api.php"
OFF = "https://world.openfoodfacts.org/api/v2/search"
WIKI = "https://en.wikipedia.org/w/api.php"
WIKIDATA = "https://www.wikidata.org/w/api.php"
# Curated page-to-concept links. Wikidata terms inherit the concept label,
# including translations and synonyms, and still need a bilingual review.
CONCEPT_PAGES = {
    "broccoli": "Broccoli", "cabbage": "Cabbage", "cauliflower": "Cauliflower",
    "brown-rice": "Brown rice", "white-rice": "White rice", "glutinous-rice": "Glutinous rice",
    "coconut-milk": "Coconut milk", "coconut-oil": "Coconut oil", "condensed-milk": "Condensed milk",
    "evaporated-milk": "Evaporated milk", "dark-soy-sauce": "Dark soy sauce",
    "fish-ball": "Fish ball", "flat-rice-noodles": "Shahe fen", "garlic": "Garlic",
    "lettuce": "Lettuce", "potato": "Potato", "rice-flour": "Rice flour",
    "rice-vermicelli": "Rice vermicelli", "salted-egg": "Salted duck egg",
    "shallot": "Shallot", "spinach": "Spinach", "spring-onion": "Scallion",
    "sweet-potato": "Sweet potato", "tempeh": "Tempeh", "tofu": "Tofu",
    "tomato": "Tomato", "tomato-sauce": "Tomato sauce", "water-spinach": "Ipomoea aquatica",
}
# Category labels are weak supervision. They do not attest photo contents.
PHOTO_CATEGORIES = {
    "brinjal": ["Eggplant", "Thai eggplant", "Solanum melongena"],
    "carrot": ["Carrots as food", "Carrots"],
    "garlic": ["Garlic bulbs", "Garlic cloves", "Garlic"],
    "ginger": ["Ginger rhizomes", "Ginger as food"],
    "potato": ["Potatoes", "Potato tubers"],
    "tomato": ["Tomatoes", "Tomatoes on white background", "Red tomatoes"],
    "other-produce": ["Apples", "Banana fruits", "Cucumbers"],
    "packaged": ["Food packaging", "Food cans"],
    "kitchen-objects": ["Cutting boards", "Kitchen knives", "Cooking pots"],
    "prepared": ["Soups", "Fried rice", "Pizzas"],
    "mixed": ["Vegetable salads", "Mixed vegetables"],
    "household": ["Scissors", "Shoes", "Pencils"],
    "empty-scenes": ["Empty plates", "Empty bowls"],
    "unusable": ["Motion blur", "Out of focus"],
}
PRODUCT_CATEGORIES = {
    "brown-rice": ["brown-rices"],
    "coconut-milk": ["coconut-milks"],
    "coconut-oil": ["coconut-oils"],
    "condensed-milk": ["sweetened-condensed-milks"],
    "rice-flour": ["rice-flours"],
    "rice-vermicelli": ["rice-vermicelli"],
    "tempeh": ["tempeh"],
    "tofu": ["tofu"],
    "white-rice": ["white-rices"],
    "NO_MATCH": ["biscuits", "ice-creams", "breakfast-cereals", "crisps", "candies",
                 "instant-noodles", "chocolates", "soft-drinks", "rice-cakes",
                 "savoury-sauces", "canned-meals", "crackers"],
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def request(url, params=None, limit=16_000_000):
    if params:
        url += "?" + urlencode(params)
    for attempt in range(3):
        try:
            req = Request(url, headers={"User-Agent": AGENT, "Accept": "*/*"})
            with urlopen(req, timeout=20) as response:
                raw = response.read(limit + 1)
                if len(raw) > limit:
                    raise ValueError("Response size limit")
                return raw
        except HTTPError as error:
            if error.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise
            retry = error.headers.get("Retry-After", "")
            delay = int(retry) if retry.isdecimal() else 2 ** attempt
            if delay > 30:
                raise
            time.sleep(delay)
        except URLError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def query(url, params, directory, key):
    path = directory / f"{key}.json"
    if not path.exists():
        raw = request(url, params)
        value = json.loads(raw)
        if "error" in value:
            raise ValueError(value["error"].get("code", "API error"))
        path.write_bytes(raw)
    return json.loads(path.read_bytes())


def products(out, pages):
    out.mkdir(exist_ok=True, parents=True)
    if (out / "source-index.json").exists():
        raise FileExistsError("Choose a new source snapshot directory")
    evidence = []
    for hint, categories in PRODUCT_CATEGORIES.items():
        for category in categories:
            for page in range(1, pages + 1):
                params = {"categories_tags": "en:" + category, "page_size": 100, "page": page,
                          "fields": "code,product_name,product_name_en,product_name_ms,brands,countries_tags,categories_tags"}
                key = f"{category}-{page}"
                if not (out / f"{key}.json").exists():
                    time.sleep(6.2)  # OFF allows 10 search requests per minute.
                try:
                    value = query(OFF, params, out, key)
                except (OSError, ValueError) as error:
                    evidence.append({"hint": hint, "params": params, "error": str(error)})
                    print(key, type(error).__name__, flush=True)
                    continue
                rows = value.get("products", [])
                evidence.append({"hint": hint, "params": params, "file": key + ".json",
                                 "sha256": sha((out / (key + ".json")).read_bytes()), "rows": len(rows)})
                print(key, len(rows), flush=True)
                if len(rows) < 100:
                    break
    write(out / "source-index.json", {"publisher": OFF, "databaseLicense": "ODbL-1.0",
                                    "labelStatus": "CATEGORY_HINT_REQUIRES_REVIEW", "queries": evidence})


def concepts(out):
    out.mkdir(exist_ok=True, parents=True)
    if (out / "manifest.json").exists():
        raise FileExistsError("Choose a new source snapshot directory")
    pages = query(WIKI, {"action": "query", "prop": "pageprops", "ppprop": "wikibase_item",
                         "titles": "|".join(CONCEPT_PAGES.values()), "format": "json"}, out, "pages")
    mapping = {page["title"]: page.get("pageprops", {}).get("wikibase_item")
               for page in pages["query"]["pages"].values()}
    linked = {label: mapping[title] for label, title in CONCEPT_PAGES.items() if mapping.get(title)}
    entities = query(WIKIDATA, {"action": "wbgetentities", "ids": "|".join(sorted(set(linked.values()))),
                                 "languages": "en|ms", "props": "labels|aliases|info", "format": "json"},
                     out, "entities")["entities"]
    rows = []
    for label, qid in linked.items():
        entity = entities[qid]
        for language in ("en", "ms"):
            terms = [entity.get("labels", {}).get(language), *entity.get("aliases", {}).get(language, [])]
            rows.extend({"label": label, "language": language, "text": term["value"], "entity": qid,
                         "revision": entity["lastrevid"]} for term in terms if term)
    write(out / "manifest.json", {"license": "CC0-1.0", "endpoint": WIKIDATA,
                                  "pagesSha256": sha((out / "pages.json").read_bytes()),
                                  "entitiesSha256": sha((out / "entities.json").read_bytes()), "terms": rows})
    print(f"{len(rows)} terms from {len(linked)} linked concepts", flush=True)


def plain(value):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", value)).split())


def photos(out, limit):
    out.mkdir(exist_ok=True, parents=True)
    if (out / "manifest.json").exists():
        raise FileExistsError("Choose a new source snapshot directory")
    directory = out / "photos"
    directory.mkdir(exist_ok=True)
    picks, evidence = {}, []
    for label, categories in PHOTO_CATEGORIES.items():
        for category in categories:
            key = re.sub(r"[^a-z0-9-]", "-", category.lower())
            params = {"action": "query", "generator": "categorymembers", "gcmtype": "file",
                      "gcmtitle": "Category:" + category, "gcmlimit": limit,
                      "prop": "imageinfo", "iiprop": "url|extmetadata|mime|size",
                      "iiurlwidth": 330, "format": "json", "formatversion": 2}
            try:
                value = query(COMMONS, params, out, key)
            except (OSError, ValueError) as error:
                evidence.append({"category": category, "error": str(error)})
                continue
            evidence.append({"category": category, "response": key + ".json",
                             "sha256": sha((out / (key + ".json")).read_bytes())})
            for page in value.get("query", {}).get("pages", []):
                info = page.get("imageinfo", [{}])[0]
                meta = info.get("extmetadata", {})
                author = plain(meta.get("Artist", {}).get("value", ""))
                license_name = meta.get("LicenseShortName", {}).get("value", "")
                url = info.get("thumburl") or info.get("url", "")
                if (info.get("mime") != "image/jpeg" or min(info.get("width", 0), info.get("height", 0)) < 300
                        or license_name not in {"CC BY 4.0", "CC BY-SA 4.0", "CC0", "Public domain"}
                        or not author or urlparse(url).hostname not in {"upload.wikimedia.org", "thumb.wikimedia.org"}):
                    continue
                row = picks.setdefault(page["pageid"], {"label": label, "source": "Wikimedia Commons",
                    "sourceId": page["pageid"], "title": page["title"], "url": url, "author": author,
                    "filePage": info["descriptionurl"], "license": license_name, "categories": [],
                    "originalWidth": info["width"], "originalHeight": info["height"]})
                row["categories"].append(category)
                if row["label"] != label:
                    row["conflict"] = True
            print(category, len(picks), flush=True)

    def download(row):
        from io import BytesIO
        from PIL import Image

        if row.get("conflict"):
            return None
        path = directory / f'{row["sourceId"]}.jpg'
        try:
            raw = path.read_bytes() if path.exists() else request(row["url"], limit=2_500_000)
            with Image.open(BytesIO(raw)) as image:
                if image.format != "JPEG" or min(image.size) < 100 or image.width * image.height > 16_000_000:
                    return None
                image.verify()
            if not path.exists():
                path.write_bytes(raw)
            return row | {"file": "photos/" + path.name, "sha256": sha(raw)}
        except (OSError, ValueError):
            return None

    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = [row for row in pool.map(download, picks.values()) if row is not None]
    write(out / "manifest.json", {"labelStatus": "CATEGORY_HINT_REQUIRES_REVIEW",
                                  "queries": evidence, "files": rows})
    print(f"Acquired {len(rows)} images from {len(picks)} metadata records", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=["products", "photos", "concepts"])
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--pages", type=int, default=1)
    parser.add_argument("--category-limit", type=int, default=45)
    args = parser.parse_args()
    if args.kind == "products":
        products(args.out, args.pages)
    elif args.kind == "concepts":
        concepts(args.out)
    else:
        photos(args.out, args.category_limit)
