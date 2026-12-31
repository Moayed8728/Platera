from argparse import Namespace
from collections import Counter, defaultdict
from dataclasses import asdict
import json
from pathlib import Path

import pytest

import label_development
from audit import AuditIndex, keys, load_history
from label_development import freeze_from_training, finalized_rows, Samples, source_file
from rules import Labeler, read_rules


RULES = Path(__file__).with_name("concepts.psv")


@pytest.fixture(scope="module")
def concepts():
    return read_rules(RULES)


@pytest.fixture(scope="module")
def labeler(concepts):
    return Labeler(concepts)


def product(title, *, category="", source="Open Food Facts", sku="0012345678901", brand="", quantity="", group="g1"):
    return {"record_id": f"{source}/{sku}", "group_id": group, "source": source,
            "source_id": sku, "product_name": title, "brand": brand, "quantity": quantity, "category": category}


@pytest.mark.parametrize(("title", "category", "decision", "ingredient"), [
    ("Fresh ginger", "", "MATCH", "ginger"),
    ("Serbuk halia 90g", "", "MATCH", "ground-ginger"),
    ("Ginger shampoo", "", "NO_MATCH", None),
    ("Ginger shampoo", "en:gingers", "QUARANTINE", None),
    ("Milde Seife Avocado", "en:avocados", "QUARANTINE", None),
    ("Ginger-flavoured soft drink", "", "NO_MATCH", None),
    ("Tepung gandum", "", "MATCH", "wheat-flour"),
    ("Cheddar cheese", "", "MATCH", "cheddar"),
    ("Canned whole tomatoes", "en:canned-tomatoes", "MATCH", "canned-tomato"),
    ("Santan kelapa 400 ml", "", "MATCH", "coconut-milk"),
    ("Beras basmati", "", "MATCH", "basmati-rice"),
    ("Thai jasmine rice", "", "MATCH", "jasmine-rice"),
    ("White rice", "", "MATCH", "white-rice"),
    ("Brown rice", "", "MATCH", "brown-rice"),
    ("Unspecific foreign product 未知产品", "", "QUARANTINE", None),
    ("Tomatoes", "en:dog-food", "QUARANTINE", None),
    ("Salmon oil", "en:salmons", "QUARANTINE", None),
    ("Vegan chicken breast", "en:chicken-breasts", "QUARANTINE", None),
    ("Apple Cider Vinegar Gummy", "en:apple-cider-vinegars", "NO_MATCH", None),
    ("Unknown commercial title", "en:canned-tomatoes", "QUARANTINE", None),
    ("Unspecified fresh meat", "", "ASK", None),
    ("Basmati rice or Jasmine rice", "", "ASK", None),
])
def test_identity(labeler, title, category, decision, ingredient):
    verdict = labeler.decide(product(title, category=category))
    assert (verdict.outcome, verdict.canonical) == (decision, ingredient)


def test_brand_and_source_do_not_supply_identity(labeler):
    assert labeler.decide(product("Bacon Cashews", brand="Bacon")).outcome == "QUARANTINE"
    assert labeler.decide(product("Canned tomatoes", source="Open Beauty Facts")).canonical == "canned-tomato"
    assert labeler.decide(product("Fresh santan kelapa")).language == "ms-en"


def test_stable_uuid_and_legacy_alias_import(tmp_path, concepts):
    catalog = [dict(id=key, name=concepts[key]["canonical_name"], aliases=[]) for key in list(concepts)[:47]]
    catalog.append({"id": "chicken-breast", "name": "chicken breast", "aliases": ["dada ayam sans tulang"]})
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps({"catalog": catalog}), encoding="utf-8")
    merged = read_rules(RULES, path)
    assert len(merged) == len(concepts)
    assert merged["chicken-breast"]["previous_48_id"] == "chicken-breast"
    assert merged["chicken-breast"]["backend_fixture_uuid"] == "30000000-0000-4000-8000-000000000001"
    assert merged["chicken-breast"]["concept_uuid"] == concepts["chicken-breast"]["concept_uuid"]
    assert Labeler(merged).decide(product("dada ayam sans tulang")).canonical == "chicken-breast"


def checkpoint(tmp_path, name, labeler, rows):
    path = tmp_path / f"{name}.jsonl"
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps([row, asdict(labeler.decide(row))]) + "\n")
    return path


def test_training_support_and_validation_exclusion(tmp_path, labeler, concepts):
    train_rows = [product("Ginger powder 12g"), product("Ginger powder 42g", group="g2"),
                  product("Serbuk halia", group="g3"), product("Raw ginger 100 g", group="g4")]
    train = checkpoint(tmp_path, "train", labeler, train_rows)
    frozen = freeze_from_training(train, concepts)
    assert frozen["ground-ginger"]["status"] == "supported"
    assert frozen["ground-ginger"]["training_product_groups"] == 2
    assert frozen["ginger"]["status"] == "training-singleton"
    assert "basmati-rice" not in frozen
    val = checkpoint(tmp_path, "validation", labeler, [
        product("Ginger powder 50g", group="unseen"),
        product("Basmati rice", group="unseen2", sku="0042345678901"),
    ])
    audit = AuditIndex()
    output = {}
    for name, path in [("train", train), ("validation", val)]:
        stats = {key: Counter() for key in ("decisions", "reasons", "tiers", "overlap_flags")}
        stats.update({key: defaultdict(Counter) for key in ("by_source", "by_language")})
        output[name] = list(finalized_rows(name, path, frozen, audit, set(), stats, defaultdict(Counter), Samples()))
    assert [row["decision"] for row in output["train"]] == ["MATCH", "QUARANTINE", "MATCH", "QUARANTINE"]
    assert [row["decision"] for row in output["validation"]] == ["QUARANTINE", "QUARANTINE"]
    assert "train-quantity-folded-title" in output["validation"][0]["duplicate_flags"]
    assert output["validation"][1]["evidence"] == "insufficient-training-product-support"


def test_cross_source_and_family_detection(labeler):
    original = product("Fresh organic ginger root", sku="00012345678905", brand="Market Patch", quantity="100g")
    translated = product("Halia segar", source="PriceCatcher", brand="Market Patch", quantity="100g")
    repeated = product("Fresh organic ginger roots", sku="0012345678905", source="Open Products Facts")
    index = AuditIndex(prior_names={"fresh organic ginger root"})
    index.add(original, keys(original), labeler.decide(original))
    assert "barcode" in index.exact_hits(keys(repeated))
    assert "possible-translated-branded-family" in index.potential(translated, labeler.decide(translated))
    assert index.historical_near("fresh organic ginger roots")


def test_refuse_outside_development_paths(tmp_path):
    with pytest.raises(ValueError, match="development files"):
        source_file(tmp_path, "test")
    history = tmp_path / "receipt.json"
    history.write_text(json.dumps({"scope": "unspecified", "rows": []}), encoding="utf-8")
    with pytest.raises(ValueError, match="public development"):
        load_history([history])


def test_checkpoint_rejects_changed_input_manifest(tmp_path, monkeypatch):
    source = tmp_path / label_development.PACKAGE
    source.mkdir()
    split_receipt = source / "split_audit.json"
    def receipt(train_hash):
        split_receipt.write_text(
            json.dumps({"file_sha256": {"train": train_hash, "validation": "b" * 64}}), encoding="utf-8")
    def interrupted(*args):
        raise RuntimeError("Simulated interruption")
    monkeypatch.setattr(label_development, "read_rules", lambda *args: {})
    monkeypatch.setattr(label_development, "stage", interrupted)
    catalog = tmp_path / "catalog.json"
    catalog.write_text("{}", encoding="utf-8")
    arguments = Namespace(data_dir=source, out=tmp_path/"partial", legacy_catalog=catalog,
                          prior_development=[], concepts=RULES)
    receipt("a" * 64)
    with pytest.raises(RuntimeError, match="interruption"):
        label_development.build(arguments)
    receipt("c" * 64)
    with pytest.raises(ValueError, match="new run directory"):
        label_development.build(arguments)
