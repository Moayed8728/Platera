"""Regression checks on allocation, confidence and inference-only representations."""

import numpy as np
import torch

from combined_features import CONTEXT_FEATURES, PAIR_FEATURES, K, Lexicon, ranking
from combined_labels import FamilyAudit, fold_group
from combined_train import AdaptiveRanker, apply_policy, calibrate, objective, title_guards
from combined_labels import ONTOLOGY
from rules import read_rules


def product(title, code, group, alternatives=()):
    return {"text":title,"id":f"synthetic-{code}","group":group,"code":code,
            "source":"Open Food Facts","alternatives":alternatives}


def test_audit_links_identifiers_and_quantity_family_across_sources():
    index=FamilyAudit()
    a,_=index.add(product("Green beans 100g","0012345678905","one"))
    b,_=index.add(product("Beans green 400g","xyz","two", (("fr","haricots verts"),)))
    assert index.graph.root(a)==index.graph.root(b)
    hints=index.hits(product("Haricots verts","00012345678905","other"))
    assert {"gtin","title"}<=hints
    assert "possible-near-title" not in hints


def test_allocation_follows_transitive_group_identity():
    roles={fold_group(f"group-{n}") for n in range(200)}
    assert roles=={"fit","selection","calibration"}
    assert fold_group("family-001")==fold_group("family-001")


def test_dynamic_lexicon_and_score_order():
    items=[{"id":f"item-{n}","aliases":{"en":[f"item sample {n}"]},"canonical_name":f"Sample {n}",
            "status":"supported"} for n in range(20)]
    lex=Lexicon({"concepts":items})
    fuzzy,sparse,exact=lex.lexical(["item sample 14"])
    assert exact[0,14]==1 and ranking(fuzzy,1)[0,0]==14
    assert sparse[0,14]==sparse.max()


def test_ranker_architectures_have_distinct_depth_and_finite_losses():
    pairs=torch.randn(8,K,PAIR_FEATURES)
    contexts=torch.randn(8,CONTEXT_FEATURES)
    before=None
    for widths in ((48,),(64,64,32,24)):
        ranker=AdaptiveRanker({"widths":widths,"dropout":.10})
        rank,outcome=ranker(pairs,contexts)
        assert rank.shape==(8,K) and outcome.shape==(8,3)
        params=sum(p.numel() for p in ranker.parameters())
        assert before is None or params>before
        before=params
        result=objective(rank,outcome,torch.tensor([0,0,1,2,1,2,0,1]),torch.tensor([0,1,-1,-1,-1,-1,2,-1]),
                         contexts,torch.ones(3),torch.ones(8))
        assert torch.isfinite(result)


def test_calibration_can_preserve_supported_and_clarification_under_rejection_limit():
    size=10
    gold=np.r_[np.full(35,4),np.full(80,size),np.full(8,size+1)]
    score=np.r_[np.full(35,.89),np.linspace(.01,.52,80),np.full(8,.21)]
    ask=np.r_[np.full(115,.04),np.full(8,.8)]
    evidence=(np.full(len(gold),4),score,ask,np.maximum(score,ask))
    policy=calibrate(evidence,gold,size)
    x=apply_policy(evidence,policy["match_threshold"],policy["ask_threshold"],size)
    assert np.array_equal(x,gold)


def test_title_guard_never_forces_an_ingredient_match():
    concepts=read_rules(ONTOLOGY/"concepts.psv")
    for concept in concepts.values():
        concept["status"]="supported"
    lex=Lexicon({"concepts":list(concepts.values())})
    choices=title_guards([{"text":"ginger shampoo"},{"text":"fresh meat"},{"text":"canned tomatoes"},
                          {"text":"unclear label"}],lex)
    assert choices.tolist()==[len(lex.items),len(lex.items)+1,-1,-1]
