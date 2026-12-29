"""Collect a bounded regional title sample and a second photo source."""
import argparse
import re
import time
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

from acquire import OFF, query, request, sha, write

OPENVERSE = "https://api.openverse.org/v1/images/"
INAT = "https://api.inaturalist.org/v1/observations"
REGIONAL = {
    "white-rice": "white-rices", "brown-rice": "brown-rices", "rice-flour": "rice-flours",
    "rice-vermicelli": "rice-vermicelli", "coconut-milk": "coconut-milks",
    "coconut-oil": "coconut-oils", "tofu": "tofu", "tempeh": "tempeh",
    "NO_MATCH:snacks": "crisps", "NO_MATCH:drinks": "soft-drinks", "NO_MATCH:dessert": "ice-creams",
}
QUERIES = {
    "brinjal": ("eggplant", "aubergine", "brinjal"),
    "carrot": ("fresh carrots", "raw carrot"),
    "garlic": ("garlic cloves", "garlic bulb"),
    "ginger": ("ginger root", "fresh ginger"),
    "potato": ("raw potatoes", "potato tubers"),
    "tomato": ("fresh tomatoes", "ripe tomato"),
    "other-produce": ("fresh cucumbers", "bell peppers", "apples fruit"),
    "packaged": ("biscuit package food", "canned food"),
    "kitchen-objects": ("kitchen spatula", "cutting board"),
    "prepared": ("bowl of cooked soup", "fried rice dish"),
    "mixed": ("mixed vegetables salad",),
    "household": ("stapler stationery", "shoes footwear"),
    "empty-scenes": ("empty white plate", "empty table"),
    "unusable": ("motion blur street",),
}
LICENCES = {"by", "by-sa", "cc0", "pdm"}
MISLEADING = re.compile(r"\b(?:adenocarcinoma|surgery|recipe|fried|roasted|cooked|sauce|"
                        r"salad|soup|chips|painting|illustration|flower|blossom|cake|"
                        r"mashed|pickled|pizza|pasta|seedling|seed packet)\b", re.I)


def regional(directory):
    evidence = []
    for kind, category in REGIONAL.items():
        key = "malaysia-" + category
        params = {"countries_tags": "en:malaysia", "categories_tags": "en:" + category,
                  "page_size": 28,
                  "fields": "code,product_name,product_name_en,product_name_ms,brands,countries_tags,categories_tags"}
        if not (directory / f"{key}.json").exists():
            time.sleep(6.5)
        try:
            value = query(OFF, params, directory, key)
            evidence.append({"hint": kind.split(":")[0], "params": params, "file": key + ".json",
                             "sha256": sha((directory / (key + ".json")).read_bytes()),
                             "rows": len(value.get("products", []))})
            print(category, evidence[-1]["rows"], flush=True)
        except (OSError, ValueError) as error:
            evidence.append({"hint": kind, "params": params, "error": str(error)})
            print(category, type(error).__name__, flush=True)
    write(directory / "source-index.json", {"publisher": OFF, "databaseLicense": "ODbL-1.0",
            "labelStatus": "CATEGORY_HINT_REQUIRES_REVIEW", "queries": evidence})


def flickr(directory):
    files = directory / "photos"
    files.mkdir(exist_ok=True)
    evidence, candidates = [], {}
    for label, searches in QUERIES.items():
        for search in searches:
            key = search.replace(" ", "-")
            params = {"q": search, "source": "flickr", "license": "cc0,by,by-sa,pdm", "page_size": 20}
            if not (directory / f"{key}.json").exists():
                time.sleep(2)
            try:
                value = query(OPENVERSE, params, directory, key)
            except (OSError, ValueError) as error:
                evidence.append({"search": search, "error": str(error)})
                continue
            evidence.append({"search": search, "labelHint": label, "response": key + ".json",
                             "sha256": sha((directory / (key + ".json")).read_bytes())})
            for row in value.get("results", []):
                url, title = row.get("url") or "", row.get("title") or ""
                match = re.fullmatch(r"/\d+/(\d+)_\w+(?:_\w+)?\.jpg", urlparse(url).path, re.I)
                if (not match or urlparse(url).hostname != "live.staticflickr.com"
                    or row.get("source") != "flickr" or row.get("license") not in LICENCES
                    or not row.get("creator") or not row.get("foreign_landing_url")
                    or row.get("mature") or (label in tuple(QUERIES)[:6] and MISLEADING.search(title))):
                    continue
                key_id = match.group(1)
                record = candidates.setdefault(key_id, {"source": "Flickr via Openverse",
                    "sourceId": key_id, "label": label, "url": url, "title": title,
                    "author": row["creator"], "filePage": row["foreign_landing_url"],
                    "license": row["license"], "licenseUrl": row["license_url"], "queries": []})
                record["queries"].append(search)
                if record["label"] != label:
                    record["conflict"] = True
            print(search, len(candidates), flush=True)

    def download(row):
        from PIL import Image
        if row.get("conflict"):
            return None
        file = files / f'{row["sourceId"]}.jpg'
        try:
            raw = file.read_bytes() if file.exists() else request(row["url"], limit=3_500_000)
            with Image.open(BytesIO(raw)) as image:
                if image.format != "JPEG" or min(image.size) < 224 or image.width * image.height > 16_000_000:
                    return None
                image.verify()
            if not file.exists():
                file.write_bytes(raw)
            return row | {"file": "photos/" + file.name, "sha256": sha(raw)}
        except (OSError, ValueError):
            return None

    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = [row for row in pool.map(download, candidates.values()) if row is not None]
    write(directory / "manifest.json", {"labelStatus": "SEARCH_HINT_REQUIRES_VISUAL_REVIEW",
          "queries": evidence, "files": rows})
    print(f"Acquired {len(rows)} Flickr photos", flush=True)


def inaturalist(directory):
    files = directory / "photos"
    files.mkdir(exist_ok=True)
    queries, rows = [], []
    # Broad non-food taxa for a far-OOD slice. This cannot validate food look-alikes.
    for taxon in ("Insecta", "Arachnida", "Aves"):
        params = {"taxon_name": taxon, "quality_grade": "research", "photo_license": "cc0,cc-by,cc-by-sa",
                  "photos": "true", "per_page": 30}
        key = taxon.lower()
        try:
            value = query(INAT, params, directory, key)
        except (OSError, ValueError) as error:
            queries.append({"taxon": taxon, "error": str(error)})
            continue
        queries.append({"taxon": taxon, "response": key + ".json",
                        "sha256": sha((directory / (key + ".json")).read_bytes())})
        for item in value.get("results", []):
            author = (item.get("user") or {}).get("login")
            if not author:
                continue
            for photo in item.get("photos", []):
                url = (photo.get("url") or "").replace("/square.", "/medium.")
                license_code = photo.get("license_code")
                if (license_code not in {"cc0", "cc-by", "cc-by-sa"} or urlparse(url).scheme != "https"
                        or urlparse(url).hostname not in {"inaturalist-open-data.s3.amazonaws.com", "static.inaturalist.org"}):
                    continue
                rows.append({"source": "iNaturalist", "sourceId": str(photo["id"]), "label": "wildlife",
                    "observation": item["id"], "taxon": taxon, "url": url, "author": author,
                    "license": license_code, "attribution": photo["attribution"],
                    "filePage": f'https://www.inaturalist.org/photos/{photo["id"]}'})
                break

    def download(row):
        from PIL import Image
        path = files / f'{row["sourceId"]}.jpg'
        try:
            raw = path.read_bytes() if path.exists() else request(row["url"], limit=2_000_000)
            with Image.open(BytesIO(raw)) as image:
                if image.format != "JPEG" or min(image.size) < 224 or image.width * image.height > 16_000_000:
                    return None
                image.verify()
            if not path.exists():
                path.write_bytes(raw)
            return row | {"file": "photos/" + path.name, "sha256": sha(raw)}
        except (OSError, ValueError):
            return None

    with ThreadPoolExecutor(max_workers=3) as pool:
        downloaded = [row for row in pool.map(download, rows) if row is not None]
    write(directory / "manifest.json", {"labelStatus": "WILDLIFE_TAXON_HINT_FAR_OOD",
          "queries": queries, "files": downloaded})
    print(f"Acquired {len(downloaded)} iNaturalist photos", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("regional", "flickr", "inaturalist"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if any((args.out / file).exists() for file in ("manifest.json", "source-index.json")):
        raise FileExistsError("Choose a new source snapshot directory")
    {"regional": regional, "flickr": flickr, "inaturalist": inaturalist}[args.kind](args.out)
