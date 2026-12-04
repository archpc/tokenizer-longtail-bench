"""Token selection for the o200k_base long-tail reproduction benchmark.

Selects the 100 highest-BPE-rank mergeable tokens whose bytes decode as strict
UTF-8 and re-encode to exactly one token with identical bytes, plus 20
low-rank common-token controls.

BPE rank here means position in the o200k_base merge table (merge priority),
NOT corpus frequency. High rank = late merge. Nothing here measures how often
a token occurs in real text.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

import tiktoken

ENC_NAME = "o200k_base"
N_LONGTAIL = 100
N_CONTROLS = 20

# Common-token controls: picked by *rank* (merge priority), which for these
# particular strings coincides with high corpus frequency in English.
CONTROL_STRINGS = [
    " the", " of", " and", " a", " to", " in", " is", " that", " for",
    " it", " as", " was", " with", " be", " on", " not", " this",
    " have", " from", " at",
]


def rank_table(enc) -> dict[bytes, int]:
    # _mergeable_ranks maps bytes -> id; ids are assigned in merge order.
    return dict(enc._mergeable_ranks)


def tokenize_one(enc, s: str) -> list[int]:
    return enc.encode(s, disallowed_special=())


def TRANSPORTABLE(text: str) -> bool:
    if not text or text.isspace():
        return False
    for ch in text:
        if unicodedata.category(ch) in {"Cc", "Cf", "Zl", "Zp", "Cs", "Co"}:
            return False
    return True


def classify(enc, tok: bytes, tid: int) -> dict:
    valid_utf8 = True
    text = None
    try:
        text = tok.decode("utf-8")
    except UnicodeDecodeError:
        valid_utf8 = False
    reencoded = None
    roundtrip = False
    if valid_utf8:
        ids = tokenize_one(enc, text)
        reencoded = ids
        roundtrip = ids == [tid] and enc.decode_single_token_bytes(tid) == tok
    cp = [f"U+{ord(c):04X}" for c in text] if text is not None else []
    return {
        "token_id": tid,
        "rank": tid,
        "bytes_hex": tok.hex(),
        "byte_len": len(tok),
        "valid_utf8": valid_utf8,
        "roundtrip_single_token": roundtrip,
        "text": text,
        "repr": repr(text),
        "codepoints": cp,
        "n_codepoints": len(cp),
    }


def main() -> None:
    enc = tiktoken.get_encoding(ENC_NAME)
    merges = rank_table(enc)
    rows = [classify(enc, tok, tid) for tok, tid in merges.items()]

    # Mergeable = produced by a BPE merge (>= 2 bytes), valid UTF-8, exact
    # single-token roundtrip. Transportable = no control/separator codepoints
    # and not whitespace-only, so the token can be carried through a
    # line-oriented prompt and compared byte-for-byte without escaping games.
    eligible = [
        r for r in rows
        if r["byte_len"] >= 2 and r["valid_utf8"] and r["roundtrip_single_token"]
        and TRANSPORTABLE(r["text"])
    ]
    eligible.sort(key=lambda r: r["rank"], reverse=True)  # highest rank first
    longtail = eligible[:N_LONGTAIL]

    controls = []
    for s in CONTROL_STRINGS:
        ids = tokenize_one(enc, s)
        assert len(ids) == 1, (s, ids)
        tid = ids[0]
        r = classify(enc, enc.decode_single_token_bytes(tid), tid)
        assert r["valid_utf8"] and r["roundtrip_single_token"]
        controls.append(r)

    out = {
        "encoding": ENC_NAME,
        "n_mergeable_ranks": len(merges),
        "n_special_tokens": len(enc._special_tokens),
        "max_token_value": enc.max_token_value,
        "eligible_count": len(eligible),
        "longtail": longtail,
        "controls": controls,
    }
    Path("tokens.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))
    print(f"eligible={len(eligible)} longtail={len(longtail)} controls={len(controls)}")
    print(f"rank range longtail: {longtail[0]['rank']} .. {longtail[-1]['rank']}")
    for r in longtail[:15]:
        print(r["rank"], r["byte_len"], r["repr"], r["codepoints"])


if __name__ == "__main__":
    main()
