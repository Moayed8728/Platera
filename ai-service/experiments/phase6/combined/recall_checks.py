"""Explicit checks for the optional recall experiment environment."""

import numpy as np
from scipy.stats import binom
from sklearn.ensemble import GradientBoostingClassifier

from acceptance_policy import decide, identity_columns, probability, proposal
from recall_study import fit_targeted, limit, nonmatch_blocks, rates, safe_group_allowance, subfold


def test_order_statistic_uses_groups_and_excludes_ties():
    threshold = limit(np.array([.99,.8,.8,.8,.2],dtype=np.float64),2)
    assert threshold > .8
    assert (np.array([.99,.8,.8,.8,.2]) >= threshold).sum() == 1
    n = 1800
    for risk in (.02,.03,.04,.05):
        k = safe_group_allowance(n,risk)
        assert binom.cdf(k,n,risk) <= .05 < binom.cdf(k+1,n,risk)
    assert safe_group_allowance(10,.02) == -1


def test_product_group_maximum_excludes_hard_title_guards():
    size = 5
    score = np.array([.2,.8,.3,.95,.99])
    guards = np.array([-1,-1,-1,5,-1])
    targets = np.array([5,5,5,5,1])
    row,groups = nonmatch_blocks(score,np.array([.5,.5,.01,.2,.7]),guards,targets,
                                 np.array(["A","A","B","C","D"]),size,.05)
    assert row.tolist() == [.2,.8,-np.inf,-np.inf]
    assert groups.tolist() == [.8,-np.inf,-np.inf]
    assert subfold("family-a") == subfold("family-a")
    assert len({subfold(str(i)) for i in range(100)}) == 3


def test_rejection_policy_preserves_head_identity_and_hard_title_decisions():
    ranks = np.array([[.4,.2,.1],[.1,.9,.2],[.2,.4,.9],[.1,.4,.7]],np.float32)
    logits = np.array([[2.,0.,0.],[3.,0.,0.],[0.,0.,3.],[0.,0.,5.]])
    roster = {"ids": np.array([[0,1,2]]*4), "pairs": np.zeros((4,3,14)),
              "contexts":np.zeros((4,13)), "baseline_ids":np.zeros((4,5))}
    obs = proposal(ranks,logits,roster,1.)
    proposed = decide(obs,np.array([.8,.99,.7,.03]),obs["margin"],np.array([-1,5,6,-1]),
                      {"threshold":.6,"rank_margin":0.},5,.4)
    assert proposed.tolist() == [0,5,6,5]
    auxiliary = decide(obs,np.array([.8,.99,.7,.03]),obs["margin"],np.array([-1,5,6,-1]),
                       {"threshold":.6,"rank_margin":0.},5,.4,"frozen_ask")
    assert auxiliary.tolist() == [0,5,6,6]
    assert identity_columns(np.array([0,1]),[["a","b"],["x","y"]],
        {"parents":[["a","b"]],"ids":[1],"strength":.25}).tolist() == [[.25,0.],[0.,.25]]


def test_serialized_verifier_matches_fitted_tree_probabilities():
    rng = np.random.default_rng(60810)
    x = rng.normal(size=(180,4))
    y = x[:,0] * x[:,1] + x[:,2] > 0
    observed = {"features": x}
    serialized = fit_targeted(observed,np.arange(len(x)),y)
    fitted = GradientBoostingClassifier(n_estimators=85,learning_rate=.055,max_depth=2,
                                        min_samples_leaf=35,subsample=.80,random_state=63021).fit(x,y)
    assert np.allclose(probability("targeted_rejection",serialized,observed,[]),fitted.predict_proba(x)[:,1])


def test_no_accepts_have_undefined_conditional_identity_precision():
    result = rates(np.array([4, 4, 4]), np.array([1, 2, 4]), 4)
    assert result["conditional_identity_accuracy"] is None
    assert result["exact_supported_recall"] == 0
