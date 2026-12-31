"""Candidate-agnostic lexical and local E5 features from product titles only."""

from collections import Counter, defaultdict
import os
from pathlib import Path
import re
import sys

import numpy as np
from rapidfuzz import fuzz, process
import torch
from transformers import AutoModel, AutoTokenizer

from combined_data import HERE, digest
from rules import ANALOGUE, FLAVORED, FOOD_ROLE, NONFOOD_TITLE, normalize, unpack


sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent/"recovery"))
from semantic_encoder import encoder_spec


K = 12
PAIR_FEATURES = 14
CONTEXT_FEATURES = 13
BASELINES = ("exact", "rapidfuzz", "bm25", "dense", "hybrid")
FROZEN_FILES = ("config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json",
                "sentencepiece.bpe.model", "special_tokens_map.json", "LICENSE")
ASK_CUES = re.compile(r"\b(?:or|atau|ou|which|unspecified|jenis tak pasti|jenis apa|any type)\b")
PREPARATIONS = ("ground", "powder", "dried", "canned", "fresh", "frozen", "smoked", "oil", "sauce",
                "serbuk", "kering", "segar", "minyak", "sos")


def seal_spec(directory, receipt=None):
    spec = encoder_spec(directory, receipt)
    known = spec["files"]
    files = {name: digest(directory/name) for name in FROZEN_FILES if (directory/name).is_file()}
    if not {"config.json", "model.safetensors", "tokenizer.json"} <= files.keys():
        raise ValueError("The local encoder is incomplete")
    if any(files.get(name) != expected for name,expected in known.items()):
        raise ValueError("Cached pretrained encoder differs from its pinned receipt")
    return spec | {"files": files, "query_prefix": "query: ", "passage_prefix": "passage: ",
                   "max_tokens": 64, "pooling": "attention-mask mean and L2 normalization"}


class Encoder:
    def __init__(self, directory, spec, device, batch):
        for name,expected in spec["files"].items():
            if name not in FROZEN_FILES or digest(Path(directory)/name) != expected:
                raise ValueError(f"Encoder asset checksum mismatch: {name}")
        os.environ["TOKENIZERS_PARALLELISM"] = "false"
        self.tokenizer = AutoTokenizer.from_pretrained(directory, local_files_only=True, trust_remote_code=False)
        self.net = AutoModel.from_pretrained(directory, local_files_only=True, trust_remote_code=False,
                                             use_safetensors=True, torch_dtype=torch.float16 if device=="cuda"
                                             else torch.float32).to(device).eval()
        self.device, self.batch, self.spec = device, batch, spec

    @torch.inference_mode()
    def encode(self, texts, guard=None, *, passage=False):
        prefix = self.spec["passage_prefix" if passage else "query_prefix"]
        block = []
        for offset in range(0, len(texts), self.batch):
            if guard:
                guard.check()
            subset = [prefix + text for text in texts[offset:offset+self.batch]]
            tokens = self.tokenizer(subset, padding=True, truncation=True, return_tensors="pt",
                                    max_length=self.spec["max_tokens"]).to(self.device)
            mask = tokens["attention_mask"][...,None]
            hidden = self.net(**tokens).last_hidden_state.float()
            vector = (hidden*mask).sum(1) / mask.sum(1).clamp_min(1)
            block.append(torch.nn.functional.normalize(vector, dim=1).cpu().numpy())
        return np.concatenate(block, axis=0)


def ranking(matrix, k):
    k = min(k, matrix.shape[1])
    keys = np.argpartition(-matrix, k-1, axis=1)[:,:k]
    weights = np.take_along_axis(matrix, keys, 1)
    return np.take_along_axis(keys, np.argsort(-weights, axis=1, kind="stable"), 1)


class Lexicon:
    def __init__(self, ontology):
        self.items = [item for item in ontology["concepts"] if item["status"]=="supported"]
        self.ids = {item["id"]:i for i,item in enumerate(self.items)}
        aliases = [sorted({a for lang in item["aliases"].values() for a in map(normalize, lang) if a} |
                          {normalize(item["canonical_name"])}) for item in self.items]
        self.aliases, self.flat = aliases, [title for values in aliases for title in values]
        self.starts = np.cumsum([0, *map(len, aliases)])[:-1]
        self.anchor = np.array([self.starts[j] + values.index(normalize(self.items[j]["canonical_name"]))
                                for j,values in enumerate(aliases)])
        self.exact, terms = defaultdict(set), defaultdict(list)
        counts = [Counter(" ".join(values).split()) for values in aliases]
        lengths = [sum(counter.values()) for counter in counts]
        mean = np.mean(lengths)
        for j, (values, counter) in enumerate(zip(aliases, counts, strict=True)):
            for value in values:
                self.exact[value].add(j)
            for word, frequency in counter.items():
                terms[word].append((j, frequency*2.2/(frequency+1.2*(.25+.75*lengths[j]/mean))))
        self.postings = {word: (np.array([j for j,_ in values], dtype=np.int32),
                                np.array([weight for _,weight in values], dtype=np.float32) *
                                np.log1p((len(aliases)-len(values)+.5)/(len(values)+.5)))
                         for word,values in terms.items()}
        self.alias_tokens = [[set(a.split()) for a in values] for values in aliases]

    def lexical(self, names):
        fuzzy_alias = process.cdist(names, self.flat, scorer=fuzz.ratio, dtype=np.uint8, workers=2)
        fuzzy = np.maximum.reduceat(fuzzy_alias, self.starts, axis=1).astype(np.float32)/100.
        sparse = np.zeros(fuzzy.shape, dtype=np.float32)
        exact = np.zeros(fuzzy.shape, dtype=np.float32)
        for i, name in enumerate(names):
            for word in set(name.split()):
                row = self.postings.get(word)
                if row is not None:
                    idx, value = row
                    sparse[i,idx] += value
            exact[i,list(self.exact.get(name,()))] = 1
        return fuzzy, sparse, exact


class Engine:
    def __init__(self, ontology, encoder, guard=None):
        self.lex = Lexicon(ontology)
        self.encoder = encoder
        self.anchors = encoder.encode(self.lex.flat, guard, passage=True)
        rng = np.random.default_rng(60129)
        self.projection = rng.choice([-1.,1.], size=(self.anchors.shape[1],4)).astype(np.float32) / np.sqrt(self.anchors.shape[1])

    def batch(self, texts, query):
        names = [unpack(t) for t in texts]
        alias_dense = query @ self.anchors.T
        dense = np.maximum.reduceat(alias_dense, self.lex.starts, axis=1)
        canonical = alias_dense[:,self.lex.anchor]
        fuzzy, sparse, exact = self.lex.lexical(names)
        rms = np.minimum(sparse/9,1)
        hybrid = .48*dense + .30*fuzzy + .22*rms + .35*exact
        idx = ranking(hybrid, K)
        hits = np.take_along_axis
        ctx = np.array([[len(name.split())/32, len(name)/200,
                         bool(FOOD_ROLE.search(name) or NONFOOD_TITLE.search(name)),
                         bool(FLAVORED.search(name)), bool(ANALOGUE.search(name)), bool(ASK_CUES.search(name)),
                         len(self.lex.exact.get(name,())), bool(re.search(r"\d",text))]
                        for name,text in zip(names,texts,strict=True)], dtype=np.float32)
        leaders = ranking(dense, 2)
        ds = hits(dense, leaders,1)
        ctxt = np.column_stack((ctx, ds[:,0], ds[:,0]-ds[:,1], fuzzy.max(1), rms.max(1), hybrid.max(1)))
        affinity = (query @ self.projection)[:,None,:] * (self.anchors[self.lex.anchor[idx]] @ self.projection)
        contain = np.zeros(idx.shape, np.float32)
        form = np.zeros(idx.shape, np.float32)
        for i, name in enumerate(names):
            tokens = set(name.split())
            actual = tokens.intersection(PREPARATIONS)
            for col,j in enumerate(idx[i]):
                terms = self.lex.alias_tokens[j]
                contain[i,col] = max(len(t&tokens)/max(len(t),1) for t in terms)
                form[i,col] = any(bool(actual & t) for t in terms)
        scalars = np.stack((hits(dense,idx,1), hits(canonical,idx,1), hits(fuzzy,idx,1), hits(rms,idx,1),
                            hits(exact,idx,1), hits(hybrid,idx,1), contain, form,
                            hits(dense,idx,1)-ds[:,0,None],
                            hits(hybrid,idx,1)-hybrid.max(axis=1)[:,None]), axis=2)
        pair = np.concatenate((scalars, affinity.astype(np.float32)), axis=2)
        base_index, base_scores = [], []
        for matrix in (exact,fuzzy,rms,dense,hybrid):
            order = ranking(matrix,2)
            base_index.append(order[:,0])
            base_scores.append(hits(matrix,order,1))
        return {"pairs": pair, "contexts": ctxt.astype(np.float32), "ids": idx.astype(np.int16),
                "baseline_ids": np.column_stack(base_index).astype(np.int16),
                "baseline_scores": np.stack(base_scores,axis=1).astype(np.float32),
                "dense_best": leaders.astype(np.int16), "dense_leaders": ds.astype(np.float32),
                "dense_at_shortlist": hits(dense,idx,1).astype(np.float32)}
