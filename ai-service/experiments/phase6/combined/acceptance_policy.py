"""Portable acceptance policies for the unchanged combined-v1 matching heads."""

import numpy as np
from scipy.special import expit, softmax


def proposal(ranks, logits, data, temperature):
    """Compute title-only features and preserve the frozen head's top ID."""
    nq = len(ranks)
    best = np.argmax(ranks, axis=1)
    p = softmax(ranks.astype(np.float64), axis=1)
    runner = np.partition(p, -2, axis=1)[:, -2]
    best_p = p[np.arange(nq), best]
    gap = best_p - runner
    odds = logits.astype(np.float64) / temperature
    decision = softmax(odds, axis=1)
    cid = data["ids"][np.arange(nq), best]
    pairs = data["pairs"][np.arange(nq), best]
    votes = (data["baseline_ids"] == cid[:, None]).astype(np.float32)
    pred = np.column_stack((
        odds[:, 0] - odds[:, 1], odds[:, 0] - odds[:, 2],
        decision, best_p, gap, pairs, data["contexts"], votes,
    )).astype(np.float64)
    if not np.isfinite(pred).all():
        raise ValueError("Frozen prediction contains a nonfinite value")
    return {"cid": cid, "margin": gap, "features": pred,
            "legacy_score": decision[:, 0] * np.sqrt(best_p),
            "ask_probability": decision[:, 2], "ask_largest": np.argmax(decision, axis=1) == 2}


def identity_columns(cids, catalogue, features):
    """Append capped-strength parent and canonical indicators for shrinkage."""
    columns = []
    for key in features["parents"]:
        columns.append([catalogue[i][:2] == key for i in cids])
    for index in features["ids"]:
        columns.append(cids == index)
    if not columns:
        return np.empty((len(cids), 0))
    return np.ascontiguousarray(np.array(columns, dtype=np.float64).T * features["strength"])


def matrix(kind, observation, spec, catalogue):
    x = observation["features"]
    if kind == "class_logistic":
        return np.column_stack((x, identity_columns(observation["cid"], catalogue, spec)))
    return x


def probability(kind, spec, observation, catalogue):
    if kind == "global":
        if spec["reliability"] is None:
            return observation["legacy_score"].copy()
        x, y = spec["reliability"]
        return np.interp(observation["legacy_score"], x, y)
    x = matrix(kind, observation, spec, catalogue)
    if kind in {"logistic", "class_logistic"}:
        vals = (x - spec["mean"]) / spec["scale"]
        return expit(vals @ np.asarray(spec["coef"]) + spec["bias"])
    if kind == "targeted_rejection":
        score = np.full(len(x), spec["initial_log_odds"])
        for tree in spec["trees"]:
            left = np.asarray(tree["left"])
            right = np.asarray(tree["right"])
            feature = np.asarray(tree["feature"])
            threshold = np.asarray(tree["threshold"])
            leaf = np.asarray(tree["leaf"])
            node = np.zeros(len(x), dtype=int)
            while (left[node] >= 0).any():
                active = np.flatnonzero(left[node] >= 0)
                here = node[active]
                node[active] = np.where(x[active, feature[here]] <= threshold[here], left[here], right[here])
            score += spec["step"] * leaf[node]
        return expit(score)
    raise ValueError("Unknown acceptance policy")


def acceptance_score(kind, spec, observation, catalogue):
    # The unmodified joint score is ranked directly. Isotonic steps are only for reliability.
    observed = observation["legacy_score"] if kind == "global" else probability(kind, spec, observation, catalogue)
    return observed.astype(np.float64)


def decide(observation, score, margins, guards, policy, size, fallback_ask, ambiguity="guard"):
    accepts = (score >= policy["threshold"]) & (margins >= policy["rank_margin"])
    result = np.where(accepts, observation["cid"], size).astype(np.int64)
    if ambiguity == "frozen_ask":
        asks = observation["ask_largest"] & (observation["ask_probability"] >= fallback_ask)
        result[(~accepts) & asks] = size + 1
    elif ambiguity != "guard":
        raise ValueError("Unknown ambiguity policy")
    return np.where(guards >= size, guards, result)
