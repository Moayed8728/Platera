"""Traceable Wordnet Bahasa terms and distinct developer-authored query scenarios."""

from pathlib import Path

from matching import normalize


# The culinary sense was selected explicitly. Broader terms such as 'udang',
# 'bawang merah' and 'beras merah' can refer to different catalogue concepts.
WORDNET = {
    "07714990-n": ("broccoli", {"brokoli"}),
    "07713895-n": ("cabbage", {"kubis"}),
    "07804543-n": ("brown-rice", {"beras perang"}),
    "07840672-n": ("coconut-milk", {"santan"}),
    "07674161-n": ("coconut-oil", {"minyak kelapa"}),
    "07818277-n": ("garlic", {"bawang putih"}),
    "11986306-n": ("lettuce", {"selada"}),
    "07710616-n": ("potato", {"kentang", "ubi kentang"}),
    "07736692-n": ("spinach", {"bayam"}),
    "12827684-n": ("sweet-potato", {"keledek", "ubi keledek"}),
    "07709881-n": ("tofu", {"tauhu", "taukua", "tahu"}),
    "07734017-n": ("tomato", {"tomato", "tomat"}),
}


# Exact catalogue identifiers, neutral learner-authored query wording and
# descriptions. These examples are synthetic linguistic supervision.
GROCERY = """
anchovies|ikan bilis kering untuk sambal|dried ikan bilis tanpa kepala
beef-brisket|bahagian dada lembu untuk sup|fresh daging brisket untuk stew
beef-mince|daging lembu cincang halus|lean daging lembu kisar
broccoli|jambak brokoli hijau|fresh florets brokoli hijau
brown-rice|beras perang bijirin penuh|brown beras long grain
cabbage|kubis bulat daun hijau|green kobis untuk coleslaw
cauliflower|bunga kubis putih segar|fresh kubis bunga florets
chicken-breast|daging dada ayam tanpa tulang|dada ayam boneless fillet
chicken-egg|telur ayam gred b|free range telur ayam
chicken-stock|stok rebusan tulang ayam|liquid stok ayam tanpa garam
chicken-thigh|daging paha ayam tanpa kulit|boneless paha ayam potong
chili-sauce|sos cili merah dalam botol|bottled sos cili pedas
coconut-milk|santan perahan kelapa tanpa gula|unsweetened santan kelapa kotak
coconut-oil|minyak daripada isi kelapa|minyak kelapa virgin cooking
condensed-milk|susu pekat manis bertin|sweetened susu pekat dalam tin
dark-soy-sauce|kicap soya gelap pekat|dark kicap soya untuk warna
dried-chili|cili kering untuk dikisar|dried cili merah whole pods
duck-egg|telur itik segar untuk masak|fresh telur itik mentah
evaporated-milk|susu sejat tanpa gula|canned susu cair evaporated
fish-ball|bebola ikan untuk sup|frozen bebola ikan putih
flat-rice-noodles|kuetiau leper daripada beras|fresh kuetiau wide rice noodles
fresh-milk|susu lembu segar tanpa perisa|pasteurized susu segar plain
fresh-red-chili|cili merah hidup belum dikeringkan|fresh cili merah long pods
garlic|ulas bawang putih untuk tumis|peeled bawang putih cloves
glutinous-rice|beras pulut putih untuk kukus|sticky beras pulut wholegrain
grated-coconut|isi kelapa parut yang segar|unsweetened kelapa parut
lamb-shoulder|daging bahu biri biri muda|bone-in bahu kambing biri biri
lettuce|daun selada untuk ulam|fresh daun salad iceberg lettuce
light-soy-sauce|kicap soya cair masin|light kicap soya untuk perap
mackerel|ikan kembung segar seekor|fresh ikan kembung whole
potato|ubi kentang putih mentah|fresh ubi kentang untuk stew
prawn|udang mentah tanpa kulit|frozen udang peeled mentah
red-onion|bawang besar merah bulat|large bawang besar merah
rice-flour|tepung beras putih halus|plain tepung beras non glutinous
rice-vermicelli|bihun beras nipis kering|dried bihun beras fine noodles
salted-egg|telur masin yang belum dimasak|telur itik asin raw
shallot|bawang merah kecil seulas|small bawang merah shallot bulbs
spinach|daun bayam hijau segar|green daun bayam fresh
spring-onion|daun bawang dengan pangkal putih|fresh daun bawang stalks
sweet-potato|ubi keledek berisi jingga|orange flesh ubi keledek
tempeh|kepingan tempe daripada kacang soya|fermented tempe soya block
tofu|ketulan tauhu keras putih|firm tauhu soya untuk stir fry
tomato|buah tomato merah yang masak|fresh buah tomato merah Roma
tomato-sauce|sos tomato dalam botol|bottled sos tomato plain
water-spinach|batang dan daun kangkung|fresh kangkung stems
white-rice|beras putih biasa biji panjang|long grain beras putih
whole-chicken|ayam seekor yang sudah dibersihkan|dressed ayam seekor fresh
yellow-noodles|mi kuning basah untuk goreng|fresh mee kuning wheat noodles
""".strip()


SCENARIOS = (
    ("select", "bath-fragrance", None, "losyen badan wangi santan", "coconut milk scented losyen badan"),
    ("select", "rice-form", "?", "beras pulut atau beras putih biasa", "beras sticky atau ordinary white"),
    ("select", "coconut-form", "grated-coconut", "kelapa yang disiat halus untuk tabur", "kelapa shredded untuk topping"),
    ("select", "vegetable-nicknames", "water-spinach", "sayur kangkong bertangkai panjang", "kangkong long stem fresh"),
    ("select", "wrapped-rice", None, "pulut panggang berinti serunding", "pulut panggang with spicy filling"),
    ("calibrate", "instant-savoury-dishes", None, "mi segera sup ayam paket", "instant mi sup chicken flavour"),
    ("calibrate", "garlic-body-care", None, "perapi rambut ekstrak bawang", "hair conditioner dengan ekstrak garlic"),
    ("calibrate", "non-dairy-milk", None, "minuman oat perisa susu", "oat drink perisa susu segar"),
    ("calibrate", "onion-size", "?", "bawang merah besar atau kecil", "bawang merah large onion atau shallot"),
    ("calibrate", "chicken-stock-vs-meat", "chicken-stock", "air kaldu ayam dalam kotak", "air rebusan ayam boxed broth"),
    ("calibrate", "plain-milk-vs-powder", "fresh-milk", "susu lembu cecair tanpa gula", "plain liquid susu lembu"),
    ("calibrate", "rice-flour-vs-mix", "rice-flour", "tepung daripada beras biasa sahaja", "tepung rice only tanpa premix"),
    ("benchmark", "prepared-tofu-snack", None, "tauhu sumbat dengan sayuran dan sos", "tauhu sumbat ready to eat"),
    ("benchmark", "potato-seasoning-packet", None, "serbuk perasa kentang bakar", "baked potato flavour serbuk perasa"),
    ("benchmark", "coconut-dessert", None, "agar agar santan pandan siap makan", "pandan santan jelly untuk dessert"),
    ("benchmark", "lamb-choice", "?", "daging biri biri bahu atau rusuk", "lamb bahu atau ribs"),
    ("benchmark", "specific-fresh-milk", "fresh-milk", "susu lembu yang dipasteur tanpa perisa", "susu lembu pasteurised no flavour"),
    ("benchmark", "chicken-cut-retail", "chicken-thigh", "bahagian peha ayam dibuang tulang", "peha ayam deboned chilled"),
    ("benchmark", "processed-coconut", "coconut-milk", "perahan isi kelapa jenis cecair", "cecair perahan kelapa cooking milk"),
    ("benchmark", "mackerel-local", "mackerel", "kembung mentah belum disiang", "whole kembung mentah uncleaned"),
    ("benchmark", "starch-form", "glutinous-rice", "pulut mentah untuk ketupat", "raw pulut grains untuk ketupat"),
    ("benchmark", "tofu-regional", "tofu", "taukua mampat untuk digoreng", "pressed taukua block"),
    ("benchmark", "savory-soy-sauce", "light-soy-sauce", "kicap cair daripada kacang soya", "kicap cair soy untuk masak"),
    ("benchmark", "salted-egg-flavour", None, "kerepek bersalut serbuk telur masin", "salted telur masin flavoured crisps"),
    ("benchmark", "packed-bouillon-vs-broth", "?", "stok ayam cecair atau kiub", "stok ayam liquid or cube"),
)


def annotated(text, answer, language, split, family, origin="AUTHORED_MULTILINGUAL_V1", evidence="AUTHORED_CONTRACT"):
    return {"text": text, "label": answer, "identity": normalize(text), "split": split, "group": family,
            "origin": origin, "labelEvidence": evidence, "language": language,
            "kind": "hard-negative" if answer is None else "ambiguity" if answer == "?" else "ingredient-title"}


def multilingual_rows(wordnet: Path):
    for line in wordnet.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if line.startswith("#") or len(parts) < 3:
            continue
        synset, field, term = parts[:3]
        if synset in WORDNET and field == "zsm:lemma":
            answer, allowed = WORDNET[synset]
            if term in allowed:
                yield annotated(term, answer, "ms", "train", f"wordnet-culinary:{answer}", "WORDNET_BAHASA",
                                "DEVELOPER_CULINARY_SENSE_CROSSWALK") | {"sourceId": synset}
    for line in GROCERY.splitlines():
        answer, ms, mixed = line.split("|")
        for text, lang in ((ms, "ms"), (mixed, "mixed")):
            yield annotated(text, answer, lang, "train", f"grocery-template:{answer}")
    for split, scenario, answer, ms, mixed in SCENARIOS:
        for text, lang in ((ms, "ms"), (mixed, "mixed")):
            yield annotated(text, answer, lang, split, f"multilingual-scenario:{scenario}")
