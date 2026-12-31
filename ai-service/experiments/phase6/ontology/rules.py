"""Explainable product-identity rules, independent of source and SKU identity."""

from collections import defaultdict
from dataclasses import dataclass
from html import unescape
import json
from pathlib import Path
import re
import unicodedata
from uuid import UUID, uuid5


VERSION = "platera-ingredient-labels-v1.1"
NAMESPACE = UUID("15f32110-84ad-462c-baf0-c28f73061cca")
DB_FIXTURES = {
    "chicken-breast": "30000000-0000-4000-8000-000000000001",
    "broccoli": "30000000-0000-4000-8000-000000000002",
    "cauliflower": "30000000-0000-4000-8000-000000000003",
}
PACK = re.compile(r"\b(?:\d+\s*[x×]\s*)?\d+(?:[.,]\d+)?\s*(?:kilograms?|kgs?|gr|g|mg|ml|cl|dl|lt|l|oz|lbs?|pcs?|kg|gm|grammes?)\b",
                  re.IGNORECASE)
PACK_COUNT = re.compile(r"\b(?:pack of \d+|\d+\s*(?:adet|pieces|pack|pk))\b", re.IGNORECASE)
SPACE = re.compile(r"\s+")
WORDS = re.compile(r"[^\w]+", re.UNICODE)
PURPOSE = re.compile(r"\b(?:for|untuk|pour|zum)\s+(?:cooking|baking|grilling|masak|goreng|tumis|cake|cuisson|kochen)$")
ALTERNATIVE = re.compile(r"\b(?:or|atau|ou|oder|o bien|ve ya|yaxud)\b")
QUALIFIERS = frozenset((
    "fresh raw frozen organic bio plain original premium whole natural untreated unsweetened authentic unspecified "
    "finely sliced chopped diced peeled loose bag packet pouch pack sachet bulk "
    "extra large small medium fine coarse peeled washed free range fillets fillet grade selected "
    "segar asli tulen mentah sejuk beku organik potong halus kasar tanpa gula gred "
    "frais fraiche surgeles surgele naturel nature biologique extra entier entiers "
    "fresco fresca congelado organico natural entero naturel ungesalzen tiefgekuhlt "
    "teze taze sade dona dondurulmus yeni iri kicik buyuk"
).split())

AMBIGUOUS = {
    "meat": "proteins/meat/", "fresh meat": "proteins/meat/", "raw meat": "proteins/meat/",
    "daging": "proteins/meat/", "daging segar": "proteins/meat/", "viande fraiche": "proteins/meat/",
    "chicken": "proteins/poultry/chicken", "ayam": "proteins/poultry/chicken", "poulet": "proteins/poultry/chicken",
    "rice": "grains/rice/", "beras": "grains/rice/", "riz": "grains/rice/", "arroz": "grains/rice/",
    "milk": "dairy/milk/", "susu": "dairy/milk/", "lait": "dairy/milk/",
    "cheese": "dairy/cheeses/", "keju": "dairy/cheeses/", "fromage": "dairy/cheeses/",
    "egg": "proteins/eggs/", "eggs": "proteins/eggs/", "telur": "proteins/eggs/",
    "flour": "grains/flour/", "tepung": "grains/flour/", "farine": "grains/flour/",
    "oil": "oils/", "minyak": "oils/", "huile": "oils/",
    "beans": "proteins/legumes/", "kacang": "proteins/legumes/",
    "pepper": "seasoning/spices/pepper", "lada": "seasoning/spices/pepper",
    "noodles": "grains/pasta/", "mi": "grains/pasta/", "mee": "grains/pasta/",
    "butter": "dairy/fats/butter", "mentega": "dairy/fats/butter",
    "soy sauce": "seasoning/sauces/soy", "kicap": "seasoning/sauces/soy",
}

NONFOOD_TAGS = frozenset("""
non-food-products cosmetic-products shampoos shower-gels toothpastes deodorants
soaps perfumes sunscreen toiletries personal-care hair-care hair-conditioners
oral-care cosmetics laundry-supplies laundry-detergents liquid-detergent
household-chemicals cleaning-equipment-and-supplies cleaning-and-janitorial-supplies
cleaning-and-disinfecting-solutions disposable-diapers diapers printed-media
printed-publications books published-products laptop-computers tobacco-products
cigarettes pet-food dog-and-cat-food cat-food dog-food wet-cat-food dry-dog-food
pet-treats diapering dishwashers toothbrushes
""".split())
OUTSIDE_FOOD_TAGS = frozenset("""
snacks salty-snacks crisps chips potato-crisps biscuits chocolate-biscuits cookies
christmas-sweets confectioneries candies gelified-candies gummies ice-creams snack-bars
breakfast-cereals ice-cream cones candies-and-bonbons flavoured-yogurts fruit-yogurts
drinkable-yogurts rice-puddings dessert-creams cheesecakes waffles cake-mixes
prepared-meals ready-meals meals pizzas sandwiches canned-meals canned-raviolis
meals-with-chicken meals-with-fish beef-dishes chicken-nuggets chicken-sandwiches
beverages non-alcoholic-beverages sugared-beverages soft-drinks non-sugared-beverages
carbonated-drinks sodas flavoured-waters energy-drinks sports-drinks beers
vodkas spirits alcopops flavored-milks flavoured-milks adult-formula infant-formula
nutritional-supplements fruit-juices vegetable-juices
""".split())
AZ_NONFOOD = {"meiset mehsullari", "yuyucu temizleyiciler", "qab qacaq", "kosmetika", "sampunlar"}
MS_NONFOOD = {"penjagaan rumah", "penjagaan diri", "barangan mandian", "makanan haiwan"}
MS_PREPARED = {"lauk", "nasi", "tersedia minum", "minuman", "susu bayi"}
NONFOOD_TITLE = re.compile(
    r"\b(?:shampoos?|syampu|sampun|shampooing|champu|"
    r"conditioner|apres shampooing|concentrated detergent|laundry detergent|"
    r"pewangi dobi|cairan pencuci|pencuci lantai|pencuci pakaian|"
    r"toothpaste|toothbrush|ubat gigi|berus gigi|dentifrice|cepillo dental|"
    r"body lotion|hand lotion|losyen|gel douche|shower gel|sunscreen|"
    r"eau de toilette|perfume|parfum pour|soap|sabun mandi|savon liquide|"
    r"seife|handcreme|duschgel|zahnpasta|trockenshampoo|"
    r"cat food|dog food|pet food|makanan kucing|makanan anjing|"
    r"croquettes pour (?:chats|chiens)|"
    r"laptop computer|ordinateur portable|dishwasher|lave vaisselle|"
    r"diapers|lampin bayi|cigarettes|pencuci pinggan|cleaning spray)\b")
FOOD_ROLE = re.compile(
    r"\b(?:potato crisps|potato chips|crisps|kerepek|cips|"
    r"biskut|biscuits?|cookies|wafers|corn curls|crackers|"
    r"candies|gumm(?:y|ies)|milk chocolate|coklat susu|chocolat au lait|"
    r"chocolate bar|barre chocolatee|bonbons|"
    r"carbonated drink|soft drink|minuman ringan|limonad|lemonade|soda pop|"
    r"apple juice|jus de pomme|orange juice|jus d orange|"
    r"minuman berkarbonat|ketchup flavoured|"
    r"ice cream|ais krim|creme glacee|sorbet|"
    r"ready to eat|ready meal|siap makan|nasi goreng|mi segera|ayam masak merah|"
    r"instant noodles|sandwich|pizza|baby formula|rumusan bayi)\b")
FLAVORED = re.compile(r"\b(?:flavou?red|scented|flavou?r|perisa|berperisa|flaveur|aromatise|sabor a|etirli)\b")
MIXED_COMPONENT = re.compile(r"\b(?:with|avec|con|dengan|and|dan|et|ve)\b")
DISTINCT_FORM = re.compile(
    r"\b(?:powder|ground|dried|canned|tinned|brined|candied|oil|syrup|extract|"
    r"serbuk|kering|minyak|ekstrak|moulu|moulue|poudre|huile|sirop|seche|sechee|"
    r"aceite|molido|molida|polvo|liofilizado|yagi|tozu)\b")
ANALOGUE = re.compile(r"\b(?:vegan|plant based|plantbased|veggie|vegetarian|meatless|fishless|dairy free|"
                      r"vegetal|vegetale|vegetalien|vegetalienne|imitasi|bukan daging)\b")
FOOD_SCRIPT = re.compile(r"[\u3040-\u30ff]")
HAN_SCRIPT = re.compile(r"[\u3400-\u9fff]")
MS_CUES = frozenset("beras tepung ubi bawang ikan daging santan sos kicap serbuk segar telur minyak asli tanpa putih hitam masin perisa kacang dan untuk".split())
EN_CUES = frozenset("fresh raw frozen ground whole unsalted sweetened milk rice sauce dried powder oil slices unsweetened cooking plain free flavour flavor".split())
LANGUAGE_CUES = {
    "fr": frozenset("avec sans farine lait cafe huile boeuf poulet sucre fraiche frais nature huile pur beurre vinaigre seche seches".split()),
    "es": frozenset("harina mantequilla desnatada sin con azucar leche aceite queso atun molido molida".split()),
    "az": frozenset("yagi tozu baliqi duyu nisastasi qiymesi qirmizi teze qabartma sudu duzu".split()),
    "de": frozenset("mehl weizenmehl rogggenmehl sonnenblumenol kartoffeln ungesalzen zucker tiefgekuhlt".split()),
}


def normalize(value):
    decomposed = unicodedata.normalize("NFKD", value.casefold().replace("ə", "e").replace("ı", "i"))
    folded = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return SPACE.sub(" ", WORDS.sub(" ", folded.replace("_", " "))).strip()


def unpack(value):
    value = unicodedata.normalize("NFKC", unescape(value))
    return normalize(PACK_COUNT.sub(" ", PACK.sub(" ", value)))


@dataclass(frozen=True)
class Verdict:
    outcome: str
    canonical: str | None
    reason: str
    strength: str
    alternatives: tuple = ()
    language: str = "und"
    language_evidence: str = "unresolved"


def read_rules(path, legacy_path=None):
    concepts = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        key, name, hierarchy, tags, alias = line.split("|")
        if key in concepts or not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", key):
            raise ValueError(f"Invalid concept on line {number}")
        words = {"en": [name]}
        for item in alias.split(";") if alias else []:
            language, phrases = item.split("=", 1)
            words.setdefault(language, []).extend(phrases.split("~"))
        concepts[key] = {"id": key, "canonical_name": name, "hierarchy": hierarchy.split("/"),
                         "tags": [tag for tag in tags.split("~") if tag],
                         "aliases": {lang: sorted(set(terms)) for lang, terms in words.items()},
                         "previous_48_id": None, "concept_uuid": str(uuid5(NAMESPACE, key)),
                         "backend_fixture_uuid": DB_FIXTURES.get(key), "recognition_only": True}
    if legacy_path:
        reference = json.loads(legacy_path.read_bytes())
        catalog = reference["catalog"]
        if len(catalog) != 48 or len({row["id"] for row in catalog}) != 48:
            raise ValueError("Expected the prior 48-ingredient development catalogue")
        for item in catalog:
            current = concepts[item["id"]]
            current["previous_48_id"] = item["id"]
            current["previous_48_name"] = item["name"]
            current["aliases"]["en"] = sorted(set([*current["aliases"]["en"], item["name"]]))
            current["aliases"]["ms"] = sorted(set([*current["aliases"].get("ms", []), *item["aliases"]]))
    return concepts


class Labeler:
    def __init__(self, concepts):
        self.concepts = concepts
        self.phrases, self.tags, self.scripts = defaultdict(dict), defaultdict(set), {}
        for key, concept in concepts.items():
            for tag in concept["tags"]:
                self.tags[tag].add(key)
            for language, aliases in concept["aliases"].items():
                for value in aliases:
                    phrase = tuple(normalize(value).split())
                    if not phrase:
                        continue
                    if HAN_SCRIPT.search(value) and len(phrase) == 1:
                        self.scripts.setdefault(phrase[0], set()).add((key, language))
                    self.phrases[phrase[0]].setdefault(phrase, set()).add((key, language))
        self.families = {key: tuple(sorted(cid for cid, c in concepts.items() if "/".join(c["hierarchy"]).startswith(prefix)))
                         for key, prefix in AMBIGUOUS.items()}

    def mention(self, text):
        tokens = text.split()
        found = []
        for i, token in enumerate(tokens):
            for parts, hits in self.phrases.get(token, {}).items():
                end = i + len(parts)
                if tuple(tokens[i:end]) == parts:
                    found.append((i, end, hits))
        if self.scripts and HAN_SCRIPT.search(text):
            for phrase, hits in self.scripts.items():
                if phrase in text and phrase not in tokens:
                    found.append((0, len(tokens), hits))
        return [match for match in found if not any(
            a <= match[0] and b >= match[1] and b-a > match[1]-match[0] for a,b,_ in found)]

    @staticmethod
    def language(raw, title, candidates):
        tokens = set(title.split())
        ms, en = tokens & MS_CUES, tokens & EN_CUES
        if FOOD_SCRIPT.search(raw):
            return "ja", "kana"
        if re.search(r"[\uac00-\ud7af]", raw):
            return "ko", "hangul"
        if HAN_SCRIPT.search(raw):
            return "zh-script", "han-without-language-assumption"
        if re.search(r"[\u0600-\u06ff]", raw):
            return "arabic-script", "script-without-language-assumption"
        if re.search(r"[\u0400-\u04ff]", raw):
            return "cyrillic-script", "script-without-language-assumption"
        if ms and en:
            return "ms-en", "malay-and-english-title-cues"
        if ms:
            return "ms", "malay-title-cues"
        if re.search(r"[əıƏ]", raw):
            return "az", "azerbaijani-orthography"
        cue = {language: len(words & tokens) for language, words in LANGUAGE_CUES.items()}
        best = max(cue.values())
        if best and list(cue.values()).count(best) == 1:
            return next(lang for lang, n in cue.items() if n == best), "lexical-cues"
        if en:
            return "en", "english-title-cues"
        languages = {language for _, _, hits in candidates for _, language in hits}
        if len(languages) == 1:
            return next(iter(languages)), "registered-alias-cue"
        return "und", "unresolved"

    def decide(self, row):
        raw = row.get("product_name", "") or ""
        original = unpack(raw)
        title = original
        brand = unpack(row.get("brand", "") or "")
        if brand and f" {brand} " in f" {title} " and title != brand:
            title = SPACE.sub(" ", f" {title} ".replace(f" {brand} ", " ")).strip()
        primary = PURPOSE.sub("", title).strip()
        mentions = self.mention(primary)
        candidates = {key for _, _, hits in mentions for key, _ in hits}
        detected = self.language(raw, original, mentions)

        def verdict(outcome, reason, strength, canonical=None, options=None):
            related = candidates if options is None else options
            return Verdict(outcome, canonical, reason, strength, tuple(sorted(related - {canonical})), *detected)

        if not primary or len(primary) > 330 or not any(c.isalpha() for c in primary):
            return verdict("QUARANTINE", "blank-or-unusable-title", "unresolved")
        raw_categories = (row.get("category", "") or "").split(",")
        exact_english = [item.strip()[3:].casefold() for item in raw_categories if item.strip().casefold().startswith("en:")]
        curated_tags = set(exact_english)
        categories = {normalize(item) for item in raw_categories if item.strip()}
        category_match = set()
        for tag in reversed(exact_english):
            if tag in self.tags:
                category_match = self.tags[tag]
                break
        if NONFOOD_TITLE.search(original):
            if category_match and not (NONFOOD_TAGS & curated_tags):
                return verdict("QUARANTINE", "contradictory-nonfood-title-food-category", "review")
            return verdict("NO_MATCH", "explicit-nonfood-product-role", "title")
        if (NONFOOD_TAGS & curated_tags) or categories & (AZ_NONFOOD | MS_NONFOOD):
            if candidates and any(a == 0 and b == len(primary.split()) for a,b,_ in mentions):
                return verdict("QUARANTINE", "nonfood-category-versus-bare-ingredient-title", "review")
            return verdict("NO_MATCH", "explicit-nonfood-category", "source-taxonomy")
        outside_category = bool(OUTSIDE_FOOD_TAGS & curated_tags or categories & MS_PREPARED)
        # Brand metadata does not erase an explicit form or product role in the original title.
        outside_title = bool(FOOD_ROLE.search(original))
        tokens = primary.split()
        exact = {key for a,b,hits in mentions if a == 0 and b == len(tokens) for key,_ in hits}
        if title != original and candidates:
            removed_identities = {key for _, _, hits in self.mention(brand) for key, _ in hits}
            if removed_identities - candidates or DISTINCT_FORM.search(brand):
                return verdict("QUARANTINE", "brand-trimming-may-hide-product-identity", "review")
        if ANALOGUE.search(original) and any(self.concepts[key]["hierarchy"][0] in {"dairy", "proteins"}
                                             and self.concepts[key]["hierarchy"][1] not in {"plant", "legumes", "soy"}
                                             for key in candidates):
            return verdict("QUARANTINE", "animal-ingredient-versus-analogue-title", "review")
        if exact and (outside_title or (outside_category and not (exact & category_match))):
            return verdict("QUARANTINE", "ingredient-title-versus-prepared-product-category", "review")
        if outside_title and not exact:
            return verdict("NO_MATCH", "explicit-outside-food-product-role", "title")
        if outside_category and not (exact or (category_match & candidates)):
            return verdict("NO_MATCH", "explicit-outside-food-product-role" if outside_title else "explicit-outside-food-category",
                           "title" if outside_title else "source-taxonomy")
        family = primary if primary in self.families else " ".join(word for word in tokens if word not in QUALIFIERS)
        if family in self.families and not exact and len(self.families[family]) >= 2:
            if title != original and not category_match:
                return verdict("QUARANTINE", "bare-family-after-brand-trimming", "review", options=set(self.families[family]))
            return verdict("ASK", "underspecified-ingredient-family", "title", options=set(self.families[family]))
        if candidates and ALTERNATIVE.search(primary):
            clauses = ALTERNATIVE.split(primary, maxsplit=1)
            leading = [{key for a,b,hits in self.mention(clause.strip()) for key,_ in hits
                        if all(word in QUALIFIERS or word.isdecimal()
                               for word in clause.split()[:a] + clause.split()[b:])} for clause in clauses]
            if all(leading) and leading[0].isdisjoint(leading[1]):
                return verdict("ASK", "explicit-alternative-ingredients", "title")
        if FLAVORED.search(primary) or (MIXED_COMPONENT.search(primary) and len(candidates) > 1 and not exact):
            return verdict("QUARANTINE", "ingredient-mention-may-be-secondary", "review")
        if len(exact) == 1:
            chosen = next(iter(exact))
            if category_match and chosen not in category_match:
                return verdict("QUARANTINE", "title-category-disagree", "review")
            return verdict("MATCH", "whole-title-alias" if not category_match else "whole-title-and-category",
                           "title" if not category_match else "title+category", chosen)
        if len(exact) > 1:
            return verdict("QUARANTINE", "alias-collision", "review")
        if len(candidates) == 1:
            chosen = next(iter(candidates))
            if category_match and chosen not in category_match:
                return verdict("QUARANTINE", "title-category-disagree", "review")
            # A category cannot collapse an unregistered form into its base ingredient.
            if all(DISTINCT_FORM.search(" ".join(tokens[:a] + tokens[b:])) for a,b,_ in mentions):
                return verdict("QUARANTINE", "unregistered-or-conflicting-product-form", "review")
            if chosen in category_match and not outside_category:
                return verdict("MATCH", "title-and-specific-category", "title+category", chosen)
            for a,b,hits in mentions:
                if (all(normalize(word) in QUALIFIERS or word.isdecimal() for word in tokens[:a] + tokens[b:])
                        and not outside_category):
                    return verdict("MATCH", "alias-with-neutral-qualifiers", "title", chosen)
        if not candidates and category_match:
            return verdict("QUARANTINE", "specific-category-without-title-support", "review", options=set(category_match))
        return verdict("QUARANTINE", "conflicting-title-identities" if candidates else "no-reliable-product-identity", "unresolved")
