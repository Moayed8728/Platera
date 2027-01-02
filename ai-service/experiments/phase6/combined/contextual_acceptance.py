"""Offline acceptance scoring for a frozen proposal and an unchanged matching boundary."""

from functools import lru_cache
import re

import numpy as np
from scipy.special import expit, logit
from scipy.stats import beta
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from rules import unpack


# These qualifiers describe ordinary handling and packaging. Preparation, flavour,
# carriers and alternatives must remain visible in the whole title.
QUALIFIER = re.compile(
    r"(?:vacuum sealed|flash frozen|locally grown|farm grown|single ingredient|"
    r"in (?:a |the )?(?:sealed |reusable )?(?:pouch|bag|carton|tray|jar|bottle|sleeve|punnet|tub|packet)|"
    r"from the (?:produce section|fish counter|deli counter|bulk bin|chiller|freezer)|"
    r"dibungkus vakum|bungkus(?:an)? (?:kedap|semula)|tanpa bahan tambahan|"
    r"dalam (?:pek|bekas|dulang|botol|balang|paket)(?: tertutup)?|"
    r"fresh|plain|raw|pure|whole|organic|washed|trimmed|peeled|chilled|frozen|loose|"
    r"unsliced|boneless|skinless|unseasoned|sealed|segar|mentah|asli|tulen|organik|"
    r"sejuk beku|sejuk|dikupas|dibasuh|tanpa perasa|vacuum pack|family pack|"
    r"ukuran keluarga|retail pack)"
)


@lru_cache(maxsize=4096)
def neutral(text):
    return bool(re.fullmatch(rf"(?:{QUALIFIER.pattern}(?: |$))*", text))


class TitleAgreement:
    def __init__(self, lex):
        self.lex = lex

    def measure(self, title, proposed):
        title = unpack(title)
        words = title.split()
        tokens = set(words)
        fraction, proof = 0., False
        aliases = self.lex.aliases[proposed]
        for alias in aliases:
            terms = set(alias.split())
            if terms <= tokens:
                fraction = max(fraction, len(terms) / len(words))
            if self.lex.exact[alias] != {proposed}:
                continue
            match = re.search(rf"(?<!\S){re.escape(alias)}(?!\S)", title)
            if match and neutral(title[:match.start()].strip()) and neutral(title[match.end():].strip()):
                proof = True
        return fraction, proof


def features(data, observed, score, titles, lex):
    cid = observed["cid"]
    positions = (data["ids"] == cid[:, None]).argmax(axis=1)
    pair = data["pairs"][np.arange(len(cid)), positions]
    agreement = TitleAgreement(lex)
    title_fraction, proof = np.asarray([agreement.measure(title, j) for title, j in zip(titles, cid, strict=True)]).T
    dense = data["dense_leaders"]
    strongest_other = np.where(data["dense_best"][:, 0] == cid, dense[:, 1], dense[:, 0])
    return np.column_stack((
        logit(np.clip(score, 1e-6, 1 - 1e-6)),
        pair[:, 0] - strongest_other,  # full-title E5 agreement versus the closest alternative
        pair[:, 2], pair[:, 5], observed["margin"],
        (data["baseline_ids"] == cid[:, None]).mean(axis=1),
        title_fraction, proof, data["contexts"][:, 0],
    ))


def design(values, parents, classes, mean, scale):
    numeric = (values - mean) / scale
    if not classes:
        return numeric
    pooled = np.column_stack([parents == parent for parent in classes]) * .5
    return np.column_stack((numeric, pooled))


def fit_score(values, parents, exact, fit, pooled):
    scaler = StandardScaler().fit(values[fit])
    mean, scale = scaler.mean_, scaler.scale_
    counts = {parent: int((parents[fit] == parent).sum()) for parent in set(parents[fit])}
    classes = sorted(parent for parent, count in counts.items() if count >= 12) if pooled else []
    x = design(values, parents, classes, mean, scale)
    fitted = LogisticRegression(C=.25, max_iter=500).fit(x[fit], exact[fit])
    return {"parents": classes, "mean": mean.tolist(), "scale": scale.tolist(),
            "weights": fitted.coef_[0].tolist(), "bias": float(fitted.intercept_[0])}


def calibrated(spec, values, parents):
    x = design(values, parents, spec["parents"], np.asarray(spec["mean"]), np.asarray(spec["scale"]))
    return expit(x @ spec["weights"] + spec["bias"])


def accepted(baseline, proposal, allowed, score, threshold, size, mode):
    passed = allowed & (score >= threshold)
    if mode == "rescue":
        passed &= baseline == size
        return np.where(passed, proposal, baseline)
    result = np.where(allowed, np.where(passed, proposal, size), baseline)
    return result


def risks(result, gold, group, size):
    unknown = gold == size
    false = unknown & (result < size)
    rows, errors = int(unknown.sum()), int(false.sum())
    groups, group_errors = len(set(group[unknown])), len(set(group[false]))
    upper = float(beta.ppf(.95, group_errors + 1, groups - group_errors)) if group_errors < groups else 1.
    return {"unsupported_rows": rows, "false_rows": errors, "far": errors / rows,
            "unsupported_groups": groups, "false_groups": group_errors,
            "group_far": group_errors / groups, "group_upper_95": upper}


def choose_threshold(score, baseline, proposal, allowed, gold, group, size, mode):
    wrong_before = (gold < size) & (baseline < size) & (baseline != gold)
    best, cutoff = None, None
    for threshold in (*np.unique(score[allowed]), float(np.nextafter(1., 2.))):
        result = accepted(baseline, proposal, allowed, score, threshold, size, mode)
        risk = risks(result, gold, group, size)
        new_wrong = (gold < size) & (result < size) & (result != gold)
        if risk["group_far"] > .025 or risk["far"] > .025 or (new_wrong & ~wrong_before).any():
            continue
        hits = int(((gold < size) & (result == gold)).sum())
        losses = int(((gold < size) & (baseline == gold) & (result != gold)).sum())
        key = (hits, -losses, -risk["false_groups"], -risk["false_rows"], float(threshold))
        if best is None or key > best:
            best, cutoff = key, float(threshold)
    return cutoff
