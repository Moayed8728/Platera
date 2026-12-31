"""Features, learned ranking heads and decision metrics for semantic recovery."""

from collections import Counter
import re

import numpy as np
from scipy.stats import binomtest
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
import torch
from torch import nn
from torch.nn import functional as F

from matching import ambiguity, lexical_features, normalize


WIDTHS = {"linear": (), "ann-48": (48,), "ann-96": (96,),
          "dnn-64": (64, 64, 32), "dnn-96": (96, 96, 48, 24)}
FORMS = re.compile(r"\b(flavo[u]?red|flavo[u]?r|perisa|rasa|scented|shampoo|soap|sabun|mock|vegan alternative)\b", re.I)
PACK = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:kg|g|mg|ml|l|oz|pcs?)\b", re.I)


def label_indices(rows, catalog):
    ids = {item["id"]: index for index, item in enumerate(catalog)}
    ids.update({None: len(catalog), "?": len(catalog) + 1})
    return np.array([ids[row["label"]] for row in rows])


def lexical_bank(texts, catalog):
    terms = [[normalize(item["name"]), *(normalize(a) for a in item["aliases"])] for item in catalog]
    words = [Counter(" ".join(a).split()) for a in terms]
    document_frequency = Counter(word for doc in words for word in doc)
    mean_length = np.mean([sum(doc.values()) for doc in words])
    bm25 = np.zeros((len(texts), len(terms)), dtype=np.float32)
    lexical = []
    for i, text in enumerate(texts):
        query = normalize(text)
        lexical.append([lexical_features(query, candidates) for candidates in terms])
        for j, doc in enumerate(words):
            norm = 1.2 * (.25 + .75 * sum(doc.values()) / mean_length)
            bm25[i, j] = sum(np.log1p((len(words) - document_frequency[word] + .5) /
                                    (document_frequency[word] + .5)) * doc[word] * 2.2 / (doc[word] + norm)
                            for word in set(query.split()) & doc.keys())
    return np.asarray(lexical, dtype=np.float32), bm25, terms


def features(texts, catalog, query, anchors):
    lexical, sparse, terms = lexical_bank(texts, catalog)
    ends = np.cumsum([0, *map(len, terms)])
    similarity = query @ anchors.T
    dense = np.stack([similarity[:, a:b].max(axis=1) for a, b in zip(ends[:-1], ends[1:])], axis=1)
    main = anchors[ends[:-1]]
    rng = np.random.default_rng(60117)
    projection = rng.choice(np.array([-1., 1.], dtype=np.float32), size=(query.shape[1], 16))
    interaction = np.einsum("qd,md,df->qmf", query, main, projection, optimize=True)
    text_flags = np.array([[bool(FORMS.search(text)), bool(PACK.search(text)),
                            min(len(text.split()), 32) / 32., ambiguity(text, catalog)] for text in texts], dtype=np.float32)
    sparse_scaled = sparse / np.maximum(sparse.max(axis=1, keepdims=True), 1.)
    rank_features = np.stack((dense, query @ main.T, sparse_scaled,
                              dense - dense.max(axis=1, keepdims=True),
                              sparse_scaled - sparse_scaled.max(axis=1, keepdims=True)), axis=2)
    pair = np.concatenate((lexical, rank_features, interaction,
                           np.broadcast_to(text_flags[:, None], (*dense.shape, text_flags.shape[1]))), axis=2)
    # Signals for learning when an unsupported title has a convincingly worded candidate.
    peaks = np.sort(dense, axis=1)
    query_context = np.column_stack((text_flags, peaks[:, -1], peaks[:, -1] - peaks[:, -2],
                                     lexical[:, :, 0].max(1), sparse.max(1))).astype(np.float32)
    return np.ascontiguousarray(pair), query_context, {"dense": dense, "sparse": sparse,
                                                         "rapidfuzz": lexical[:, :, 0], "aliases": lexical[:, :, 5]}


class Ranker(nn.Module):
    def __init__(self, size, context, architecture):
        super().__init__()
        widths = WIDTHS[architecture]
        self.blocks = nn.ModuleList(nn.Sequential(nn.Linear(before, after), nn.GELU(), nn.LayerNorm(after),
                                                   nn.Dropout(.15))
                                    for before, after in zip((size, *widths), widths))
        self.rank = nn.Linear(widths[-1] if widths else size, 1)
        self.reject = nn.Linear(context + 2, 2)

    def forward(self, pair, context):
        for block in self.blocks:
            update = block(pair)
            pair = pair + update if update.shape[-1] == pair.shape[-1] else update
        logits = self.rank(pair).squeeze(-1)
        leaders = logits.topk(2, dim=1).values
        return torch.cat((logits, self.reject(torch.cat((context, leaders), dim=1))), dim=1)


def negatives(retrieval, targets, catalog):
    """Mine train-only confusing dense, sparse, fuzzy and sibling candidates."""
    k = min(6, len(catalog))
    result = np.zeros((len(targets), len(catalog)), dtype=bool)
    for method in ("dense", "sparse", "rapidfuzz"):
        order = np.argsort(-retrieval[method], axis=1, kind="stable")[:, :k]
        np.put_along_axis(result, order, True, axis=1)
    families = np.array([item["family"] for item in catalog])
    for i, target in enumerate(targets):
        if target < len(catalog):
            result[i] |= families == families[target]
            result[i, target] = False
    return result


def ranking_loss(logits, gold, mined, weights):
    main = F.cross_entropy(logits, gold, weight=weights)
    distractor = logits[:, :mined.shape[1]].masked_fill(~mined, -torch.inf).max(dim=1).values
    correct = logits.gather(1, gold[:, None]).squeeze(1)
    return main + .20 * F.softplus(distractor - correct + .40).mean()


def decide(scores, size, threshold, margin):
    ordered = np.argsort(-scores, axis=1, kind="stable")
    top, second = ordered[:, 0], ordered[:, 1]
    primary = scores[np.arange(len(scores)), top]
    alternate = scores[np.arange(len(scores)), second]
    return apply_decision(top, second, primary, alternate, size, threshold, margin)


def apply_decision(top, second, primary, alternate, size, threshold, margin):
    # Strong alternative supported classes ask. Weak evidence abstains.
    return np.where((top == size + 1) | ((top < size) & (second < size)
                    & (primary >= threshold) & (primary - alternate < margin)), size + 1,
                    np.where((top < size) & (primary >= threshold), top, size))


def calibrate(scores, gold, size):
    unknown = gold == size
    if not unknown.any() or not (gold < size).any():
        raise ValueError("Calibration needs known and unsupported examples")
    choices = []
    ordered = np.argsort(-scores, axis=1, kind="stable")
    top, second = ordered[:, 0], ordered[:, 1]
    primary, alternate = (scores[np.arange(len(scores)), index] for index in (top, second))
    thresholds = np.unique(np.r_[np.linspace(0, 1, 101), primary, np.nextafter(primary.astype(np.float64), np.inf)])
    for cut in thresholds:
        for margin in (0., .02, .05, .10):
            prediction = apply_decision(top, second, primary, alternate, size, cut, margin)
            false = int((unknown & (prediction < size)).sum())
            if false <= int(.02 * unknown.sum()):
                correct = prediction == gold
                choices.append((int(correct.sum()), int((correct & (gold < size)).sum()), -false, float(cut), margin))
    return max(choices)[-2:]


def decision_metrics(found, gold, size):
    kinds = np.minimum(np.where(found < size, 0, found-size+1), 2)
    truth = np.minimum(np.where(gold < size, 0, gold-size+1), 2)
    precision, recall, f1, support = precision_recall_fscore_support(
        truth, kinds, labels=[0, 1, 2], average=None, zero_division=0)
    _, _, exact_f1, exact_support = precision_recall_fscore_support(
        gold, found, labels=list(range(size + 2)), average=None, zero_division=0)
    hits = found == gold
    known = gold < size
    proposed = found < size
    active = support > 0
    def wilson(mask, subset):
        denominator = int(subset.sum())
        if not denominator:
            return None
        bounds = binomtest(int((mask & subset).sum()), denominator).proportion_ci(method="wilson")
        return [float(bounds.low), float(bounds.high)]

    return {
        "accuracy": float(hits.mean()), "correct": int(hits.sum()), "total": len(gold),
        "macroDecisionF1": float(f1[active].mean()), "weightedDecisionF1": float((f1 * support).sum() / len(gold)),
        "macroExactLabelF1": float(exact_f1[exact_support > 0].mean()),
        "weightedExactLabelF1": float(np.average(exact_f1, weights=exact_support)),
        "decisionConfusion": confusion_matrix(truth, kinds, labels=[0, 1, 2]).tolist(),
        "classes": {name: {"precision": float(p), "recall": float(r), "f1": float(f), "support": int(s)}
                    for name, p, r, f, s in zip(("MATCH", "NO_MATCH", "ASK"), precision, recall, f1, support)},
        "supportedCorrect": int((hits & known).sum()), "supported": int(known.sum()),
        "supportedRejected": int((known & ~proposed).sum()),
        "unsupportedAccepted": int(((gold == size) & proposed).sum()), "unsupported": int((gold == size).sum()),
        "askCorrect": int((hits & (gold == size + 1)).sum()), "ask": int((gold == size + 1).sum()),
        "wilson95": {"accuracy": wilson(hits, np.ones_like(hits)), "supported": wilson(hits, known),
                     "unsupportedFalseAccept": wilson(proposed, gold == size), "ask": wilson(hits, gold == size+1)},
    }


def paired(found, peer, gold):
    correct, baseline = found == gold, peer == gold
    wins, losses = int((correct & ~baseline).sum()), int((baseline & ~correct).sum())
    return {"wins": wins, "losses": losses, "exactTwoSidedP": float(binomtest(wins, wins + losses).pvalue) if wins + losses else 1.}
