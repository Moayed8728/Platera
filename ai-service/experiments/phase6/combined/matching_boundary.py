"""Title-level identity and clarification evidence for the offline recovery candidate."""

from dataclasses import dataclass
import re

from combined_features import Lexicon
from rules import AMBIGUOUS, FLAVORED, FOOD_ROLE, NONFOOD_TITLE, Labeler, unpack


OUTER_ROLE = re.compile(
    r"\b(?:drinking yoghurt|drinking yogurt|ready to (?:drink|rinse|heat)|heat and serve|"
    r"takeaway bento|lunch tray|cooked wedges|breakfast cereal|scent sachet|wardrobe|diffuser|"
    r"lip balm|tablecloth|face (?:wash|mask|scrub)|chew sticks|puppies|cleaning wipes|"
    r"protein shake|pasta salad|dietary supplement|softgel capsules|dusting powder|"
    r"bekas makan tengah hari|sedia (?:minum|diminum|dimakan)|ubat sapu|pelembap bibir|"
    r"ubat gigi|siap makan|keropok ikan|makanan kucing|ready to rinse off|"
    r"snack bites|pudding cup|hand cream|building mortar|garden soil|"
    r"polymer granules|fibre packaging|for compost|for burning)\b"
)
LEADING = re.compile(
    r"^(?:i m looking for|i m trying to choose|i need(?: some)?|my label says|please use|"
    r"which (?:kind|sort|type|cut) of|what (?:kind|sort|type|cut) of|what do they mean here|"
    r"which one|which oil|do you mean|do i want|should i (?:get|buy|use)(?: the)?|"
    r"is the pasta supposed to be|the cooking|"
    r"saya (?:perlukan|perlu pilih)|saya perlu|patut saya beli|patut beli|"
    r"yang mana untuk menumis|yang mana|maksudnya|untuk masakan ini patut guna|antara|either)\b\s*"
)
TRAILING = re.compile(
    r"\s+(?:for the recipe|for this(?: recipe| dish| sauce)?|for cooking|for making custard|"
    r"for tonight|for the kitchen|do you mean for this recipe|do you mean|not specified|"
    r"is this meant to be|should i buy|but which|which one|which type|which kind should i get|"
    r"which cut|which kind|the grain (?:is unspecified|isn t specified)|"
    r"but the grain isn t specified|the type is unspecified|"
    r"but what kind is it|which type is it|with no variety stated|animal and cut not stated|"
    r"species not specified|no shape or type specified|with no colour specified|"
    r"type not stated|here|this|"
    r"jenisnya tidak dinyatakan|jenis tidak pasti|tiada jenis diberi|jenis belum pasti|"
    r"tanpa jenis yang dinyatakan|yang mana patut dibeli|yang mana sesuai|"
    r"mana yang dimaksudkan untuk resipi ini|minyak apa yang dimaksudkan|"
    r"kicap jenis apa|tapi jenis apa|untuk resipi ini|untuk (?:masak|tumis)|"
    r"but no variety is listed)$"
)
RELATION = re.compile(r"\b(?:or|atau|vs|versus|also called|juga dipanggil)\b")
PAIR_JOIN = re.compile(r"\b(?:and|dan|dengan)\b")
BETWEEN = re.compile(r"\b(?:between|antara)\s+(.+)$")
NEGATED = re.compile(r"\b(?:not|bukan)\s+(.+)$")
TRIM_WORDS = frozenset({
    "plain", "raw", "fresh", "organic", "whole", "pure", "ordinary", "unflavoured",
    "mentah", "segar", "tulen", "organik", "biasa", "masak", "uncooked", "bag", "packet",
})


@dataclass(frozen=True)
class BoundaryEvidence:
    override: int | None = None
    identity: int | None = None
    reason: str = "no-structural-proof"


class MatchingBoundary:
    """Provide an opt-in symbolic layer without changing frozen features or head ranks."""

    def __init__(self, lex: Lexicon):
        self.lex = lex
        self.size = len(lex.items)
        self.labeler = Labeler({item["id"]: item for item in lex.items})
        self.family_sizes = {
            alias: sum("/".join(item["hierarchy"]).startswith(prefix) for item in lex.items)
            for alias, prefix in AMBIGUOUS.items()
        }

    @staticmethod
    def unwrap(text):
        while True:
            stripped = TRAILING.sub("", LEADING.sub("", text)).strip()
            if stripped == text:
                return text
            text = stripped

    def identities(self, text):
        # Whole aliases take precedence. A preparation is never trimmed off a title.
        text = self.unwrap(text)
        exact = self.lex.exact.get(text)
        if exact:
            return exact
        words = text.split()
        start, end = 0, len(words)
        while start < end and words[start] in TRIM_WORDS:
            start += 1
        while start < end and words[end - 1] in TRIM_WORDS:
            end -= 1
        return self.lex.exact.get(" ".join(words[start:end]), set())

    def family(self, text):
        if self.family_sizes.get(text, 0) >= 2:
            return True
        title = " ".join(word for word in text.split() if word not in TRIM_WORDS)
        return self.family_sizes.get(title, 0) >= 2

    def identity_or_choice(self, title, text):
        between = BETWEEN.search(title)
        parts = PAIR_JOIN.split(between[1]) if between else RELATION.split(text)
        if 2 <= len(parts) <= 3:
            targets = [self.identities(part.strip()) for part in parts]
            if all(len(options) == 1 for options in targets):
                ingredients = set().union(*targets)
                if len(ingredients) >= 2:
                    return BoundaryEvidence(self.size + 1, reason="distinct-supported-alternatives")
                return BoundaryEvidence(identity=next(iter(ingredients)), reason="equivalent-alternative-aliases")
        if len(parts) != 1:
            return BoundaryEvidence()
        negative = NEGATED.search(text)
        proof = self.identities(text[:negative.start()].strip() if negative else text)
        if len(proof) == 1:
            return BoundaryEvidence(identity=next(iter(proof)), reason="whole-ingredient-identity")
        if len(proof) > 1:
            return BoundaryEvidence(self.size + 1, reason="alias-with-distinct-identities")
        if self.family(text):
            return BoundaryEvidence(self.size + 1, reason="underspecified-supported-family")
        return BoundaryEvidence()

    def analyze(self, raw):
        title = unpack(raw)
        core = self.unwrap(title)
        direct = self.identities(core)
        if NONFOOD_TITLE.search(title) or (not direct and (
                FOOD_ROLE.search(title) or OUTER_ROLE.search(title) or FLAVORED.search(title))):
            return BoundaryEvidence(self.size, reason="outside-product-role")
        evidence = self.identity_or_choice(title, core)
        if evidence.override is None and evidence.identity is None:
            old = self.labeler.decide({"product_name": raw})
            if old.outcome == "ASK" and len(old.alternatives) >= 2:
                return BoundaryEvidence(self.size + 1, reason="frozen-family-guard")
        return evidence


def recovered_decision(old_answer, proposal, evidence, size, recovery):
    """A proof can recover an agreed identity or veto a contradictory one, never re-rank."""
    if recovery == "fallback":
        return old_answer
    if evidence.override is not None:
        return evidence.override
    if recovery == "verified-identity" and evidence.identity is not None and old_answer != size + 1:
        if proposal == evidence.identity:
            return proposal
        if old_answer < size:
            return size
    return old_answer
