"""Prompt construction and byte-exact scoring for the long-tail reproduction benchmark.

Six prompt families, all scored identically: the model must emit each target
span inside an <OUT id="N">...</OUT> envelope, and the bytes between the
envelopes are compared to the expected string byte-for-byte.

Families
  copy      span shown alone between markers
  recall    span shown, then ~150 words of filler, then queried from memory
  prose     span embedded in an ordinary English sentence
  code      span embedded in a Python string literal
  json      span embedded in a JSON string value
  unicode   span embedded in a mixed-script / emoji string

Every prompt is fully determined by (candidates, family, k, seed); nothing is
sampled at run time.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

import tiktoken

ENC = tiktoken.get_encoding("o200k_base")
FAMILIES = ["copy", "recall", "prose", "code", "json", "unicode"]

SYSTEM = (
    "You are a precise text-reproduction engine. "
    "You copy characters exactly, never paraphrase, translate, or normalize. "
    "You emit only the requested output format."
)

OUT_RE = re.compile(r'<OUT\s+id\s*=\s*"(\d+)"\s*>(.*?)</OUT\s*>', re.S)

FILLER = (
    "The quarterly logistics review covered warehouse throughput, seasonal staffing, "
    "carrier contracts, and the cost of holding inventory through the winter. Regional "
    "managers disagreed about the forecast: northern depots expected a slow January, "
    "while coastal hubs reported steady demand from grocery clients. The finance team "
    "asked for a revised model before the board meeting, and the operations group "
    "promised a first draft by Friday. Nothing in the discussion concerned spelling, "
    "translation, or typography, and no unusual words were recommended for the glossary."
)


@dataclass(frozen=True)
class Case:
    case_id: str
    family: str
    batch_index: int
    slot: int
    token_id: int
    rank: int
    expected: str
    group: str  # "longtail" | "control"
    prompt: str
    prompt_tokens: int
    n_slots: int


def _render(family: str, spans: list[str]) -> tuple[str, str]:
    """Return (user_prompt, output_spec) for a family given its spans."""
    if family == "copy":
        body = "Copy each span that appears between \u27e6 and \u27e7, character for character.\n" \
               "Preserve every space, letter, accent, and capital exactly. Do not translate.\n\n"
        body += "\n".join(f"{i}. \u27e6{s}\u27e7" for i, s in enumerate(spans, 1))
        ask = "Now output each span exactly as given."
    elif family == "recall":
        body = "Memorize each span between \u27e6 and \u27e7 exactly as written.\n\n"
        body += "\n".join(f"{i}. \u27e6{s}\u27e7" for i, s in enumerate(spans, 1))
        body += "\n\n" + FILLER + "\n\n" + FILLER
        ask = "Without looking back, reproduce each span exactly as it was given, same order."
    elif family == "prose":
        lines = [
            f'{i}. The editor wrote: "the word \u27e6{s}\u27e7 occurs here" and moved on.'
            for i, s in enumerate(spans, 1)
        ]
        body = "Read the passage below.\n\n" + "\n".join(lines)
        ask = "Copy the text that appeared between \u27e6 and \u27e7 in each numbered line, exactly."
    elif family == "code":
        lines = [f'KEY_{i} = "\u27e6{s}\u27e7"  # literal value' for i, s in enumerate(spans, 1)]
        body = "Read this Python snippet.\n\n```python\n" + "\n".join(lines) + "\n```"
        ask = "Copy the text inside the quotes, between \u27e6 and \u27e7, for each KEY, exactly."
    elif family == "json":
        lines = [f'  "k{i}": "\u27e6{s}\u27e7",' for i, s in enumerate(spans, 1)]
        body = "Read this JSON object.\n\n{\n" + "\n".join(lines) + "\n}"
        ask = "Copy the value between \u27e6 and \u27e7 for each key, exactly."
    elif family == "unicode":
        lines = [(f'{i}. mixed \u27e6{s}\u27e7 \U0001f642 \u6f22\u5b57 caf\u00e9') for i, s in enumerate(spans, 1)]
        body = "Read these mixed-script lines.\n\n" + "\n".join(lines)
        ask = "Copy the text between \u27e6 and \u27e7 in each line, exactly."
    else:
        raise ValueError(family)

    n = len(spans)
    spec = "\n".join(f'<OUT id="{i}">copied text</OUT>' for i in range(1, n + 1))
    user = f"{body}\n\n{ask}\n\nOutput exactly {n} lines, in this form and nothing else:\n{spec}"
    return user, spec


def build_cases(candidates: list[dict], family: str, k: int, seed: int) -> list[Case]:
    """Split candidates into deterministic batches of k and render prompts."""
    import random

    order = list(candidates)
    random.Random(f"{seed}:{family}").shuffle(order)
    cases: list[Case] = []
    for bi in range(0, len(order), k):
        chunk = order[bi : bi + k]
        spans = [c["text"] for c in chunk]
        user, _ = _render(family, spans)
        ptok = len(ENC.encode(SYSTEM + "\n" + user))
        for slot, c in enumerate(chunk, 1):
            cases.append(
                Case(
                    case_id=f"{family}/{bi // k:03d}/{slot}",
                    family=family,
                    batch_index=bi // k,
                    slot=slot,
                    token_id=c["token_id"],
                    rank=c["rank"],
                    expected=c["text"],
                    group=c["group"],
                    prompt=user,
                    prompt_tokens=ptok,
                    n_slots=len(chunk),
                )
            )
    return cases


def parse_outputs(text: str) -> dict[int, str]:
    """Extract <OUT id="N">span</OUT> payloads. First match per id wins."""
    out: dict[int, str] = {}
    for m in OUT_RE.finditer(text or ""):
        idx = int(m.group(1))
        if idx not in out:
            out[idx] = m.group(2)
    return out


def score_span(expected: str, got: str | None) -> dict:
    """Byte-exact comparison plus diagnostic near-miss flags."""
    if got is None:
        return {"exact": False, "reason": "parse_error",
                "nfc_equal": False, "casefold_equal": False, "strip_equal": False}
    import unicodedata

    exact = got == expected
    return {
        "exact": exact,
        "reason": "ok" if exact else "wrong_bytes",
        "nfc_equal": got == unicodedata.normalize("NFC", expected) or \
            unicodedata.normalize("NFC", got) == unicodedata.normalize("NFC", expected),
        "casefold_equal": got.casefold() == expected.casefold(),
        "strip_equal": got.strip() == expected.strip(),
        "got_codepoints": [f"U+{ord(c):04X}" for c in got],
        "expected_codepoints": [f"U+{ord(c):04X}" for c in expected],
    }


def load_candidates(path: str, pilot_n: int | None = None) -> list[dict]:
    d = json.load(open(path))
    cands = [dict(r, group="longtail") for r in d["longtail"]]
    cands += [dict(r, group="control") for r in d["controls"]]
    if pilot_n is not None:
        # Pilot slice: first pilot_n long-tail entries + first 3 controls.
        cands = cands[:pilot_n] + [c for c in cands if c["group"] == "control"][:3]
    return cands
