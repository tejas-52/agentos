"""Local, dependency-free text embeddings.

AgentOS stores a vector on every memory so agents can recall by meaning.
To keep the store reproducible (judges can clone and run with no API key),
the vector index always uses this deterministic hashing embedder:
word unigrams + bigrams + character trigrams, signed feature hashing,
L2-normalised. It is small, fast, and good enough for "find memories that
talk about the same things"; the graph does the rest.
"""

from __future__ import annotations

import hashlib
import math
import re

DIM = 256

_STOP = set(
    """a an the and or but if then else of to in on at by for with from as is are was were be been
    being it its this that these those we you they he she i me my our your their them us do does did
    has have had not no yes can could should would will just so than too very also into about over
    what which who whom where when why how all any some more most such only own same other""".split()
)

_TOKEN = re.compile(r"[a-z0-9][a-z0-9._\-]*")


def tokens(text: str) -> list[str]:
    return [t.strip("._-") for t in _TOKEN.findall(text.lower()) if t not in _STOP and len(t) > 1]


def _stem(t: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if len(t) > len(suf) + 3 and t.endswith(suf):
            return t[: -len(suf)]
    return t


def _bucket(feature: str) -> tuple[int, float]:
    h = hashlib.blake2b(feature.encode(), digest_size=8).digest()
    idx = int.from_bytes(h[:4], "little") % DIM
    sign = 1.0 if h[4] & 1 else -1.0
    return idx, sign


def embed(text: str) -> list[float]:
    vec = [0.0] * DIM
    toks = [_stem(t) for t in tokens(text)]
    feats: list[tuple[str, float]] = []
    for t in toks:
        feats.append(("w:" + t, 1.0))
        padded = f"#{t}#"
        for i in range(len(padded) - 2):
            feats.append(("c:" + padded[i : i + 3], 0.35))
    for a, b in zip(toks, toks[1:]):
        feats.append((f"b:{a}_{b}", 0.6))
    for f, w in feats:
        i, s = _bucket(f)
        vec[i] += s * w
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]
