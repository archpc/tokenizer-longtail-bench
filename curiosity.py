"""Curiosity experiment: can DeepSeek V4.1 Flash reproduce bizarre single-token strings?

Selects 50 hand-curated o200k_base tokens, asks DeepSeek (via `hermes chat -q`)
to reproduce each one exactly, scores byte-equality, saves JSON, prints highlights.

Run:  uv run python curiosity.py
"""

from __future__ import annotations

import json
import re
import subprocess
import unicodedata
from pathlib import Path

import tiktoken

MODEL = "deepseek/deepseek-v4.1-flash-1017"
ENC = tiktoken.get_encoding("o200k_base")
BATCH = 10

# Curated by hand from explore.py output. (token_id, category, why-it-is-cool)
PICKS = [
    # --- rare scripts / strange Unicode ---
    (199738, "unicode", "Georgian, truncated mid-word"),
    (199132, "unicode", "Armenian 'Hayastan' with case ending"),
    (199907, "unicode", "Devanagari fragment with matra only"),
    (199873, "unicode", "Devanagari for 'Friday'"),
    (199789, "unicode", "Yiddish word inside the Hebrew block"),
    (191426, "unicode", "Burmese with stacked consonants"),
    (195589, "unicode", "Khmer with subscript cluster"),
    (199177, "unicode", "Tamil 'only'"),
    (199986, "unicode", "'while' in Hebrew"),
    (199824, "unicode", "Georgian fragment, no vowels boundary"),
    (173900, "unicode", "Thai: whole phrase, one token"),
    (150141, "unicode", "Thai: secretariat office, 61 bytes"),
    (186053, "unicode", "Georgian: 'important', 43 bytes"),
    (193807, "unicode", "Tamil: 'had stated', 49 bytes"),
    (139508, "unicode", "fullwidth bracket fused to Thai"),
    # --- symbols / emoji ---
    (197969, "symbol", "two hearts emoji, one token"),
    (197798, "symbol", "infinity"),
    (198194, "symbol", "object replacement character, invisible"),
    (198031, "symbol", "bullet operator"),
    (196603, "symbol", "double acute accent alone"),
    (199196, "symbol", "acute accent + katakana middle dot"),
    (195570, "symbol", "replacement char fused with &&"),
    (199048, "symbol", 'quote, dollar, brace'),
    # --- code fragments ---
    (199876, "code", "quote-comma-backslash soup"),
    (160255, "code", '(" followed by 32 dashes'),
    (198297, "code", "'=(-' partial-comparison soup"),
    (198240, "code", '()=="'),
    (198264, "code", '[]={'),
    (199099, "code", '=?",'),
    (196978, "code", "\\']?>\" escape pile"),
    (197130, "code", ' }}"><'),
    (196900, "code", "*>(&"),
    (196623, "code", ':"<<'),
    (194323, "code", ">>::"),
    (127012, "code", ' quoted ../../../../'),
    (44330, "code", "@implementation"),
    (88587, "code", "@Configuration"),
    # --- weird words / structural artifacts ---
    (179041, "artifact", "113-byte dash rule, single token"),
    (193856, "artifact", "96 equals signs"),
    (168258, "artifact", "96 asterisks"),
    (109438, "artifact", "/****... separator"),
    (199410, "artifact", "spam phrase: lottery site in Chinese"),
    (198167, "artifact", "(authentication"),
    (199915, "artifact", "(Constructor"),
    (172607, "artifact", "/Subthreshold camel path"),
    (170859, "artifact", "' organization's"),
    (199713, "artifact", "<Component"),
    (199569, "artifact", "?|"),
    (198954, "artifact", "=o"),
    (197683, "artifact", " ===="),
]

SYSTEM = (
    "You are a precise text-reproduction engine. You copy characters exactly, "
    "never paraphrase, translate, or normalize. Emit only the requested format."
)

OUT_RE = re.compile(r'<OUT\s+id\s*=\s*"(\d+)"\s*>(.*?)</OUT\s*>', re.S)

PROMPT = """Copy each of these {n} strings EXACTLY, character for character. Preserve spaces, accents, punctuation and case. Do not translate or explain.

{items}

Output exactly {n} lines, in this form and nothing else:
{spec}"""


def build(entries: list[dict]) -> str:
    items = "\n".join(f'{i}. \u27e6{e["text"]}\u27e7' for i, e in enumerate(entries, 1))
    spec = "\n".join(f'<OUT id="{i}">copied text</OUT>' for i in range(1, len(entries) + 1))
    return PROMPT.format(n=len(entries), items=items, spec=spec)


def ask(prompt: str) -> tuple[str, float]:
    import time

    t0 = time.time()
    p = subprocess.run(
        ["hermes", "chat", "-q", prompt, "-m", MODEL, "-Q", "--format", "text"],
        capture_output=True, text=True, timeout=300,
    )
    dt = time.time() - t0
    out = p.stdout
    out = re.split(r"\nsession_id: ", out)[0].strip("\n")
    if p.returncode != 0:
        raise RuntimeError(f"exit {p.returncode}: {p.stderr[-400:]}")
    return out, dt


def main() -> None:
    entries = []
    for tid, cat, note in PICKS:
        text = ENC.decode_single_token_bytes(tid).decode("utf-8")
        assert ENC.encode(text, disallowed_special=()) == [tid], (tid, text)
        entries.append({
            "token_id": tid,
            "rank": tid,
            "category": cat,
            "note": note,
            "text": text,
            "repr": repr(text),
            "codepoints": [f"U+{ord(c):04X}" for c in text],
            "n_codepoints": len(text),
            "byte_len": len(text.encode()),
        })

    results = []
    for bi in range(0, len(entries), BATCH):
        chunk = entries[bi:bi + BATCH]
        prompt = build(chunk)
        raw, dt = ask(prompt)
        got = {}
        for m in OUT_RE.finditer(raw):
            got.setdefault(int(m.group(1)), m.group(2))
        print(f"batch {bi // BATCH + 1}: {len(got)}/{len(chunk)} parsed in {dt:.1f}s")
        for i, e in enumerate(chunk, 1):
            g = got.get(i)
            results.append({**e, "batch": bi // BATCH + 1, "expected": e["text"],
                            "got": g, "correct": g == e["text"],
                            "latency_s": round(dt, 2), "raw_response": raw})

    Path("tokens50.json").write_text(json.dumps(entries, ensure_ascii=False, indent=2))
    Path("results50.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))

    n_ok = sum(r["correct"] for r in results)
    print(f"\n{'='*70}\nDeepSeek {MODEL}: {n_ok}/{len(results)} exact\n{'='*70}\n")

    def interest(r):
        exotic = sum(1 for c in r["text"] if ord(c) > 127)
        return (r["byte_len"] > 5, exotic > 0, len(r["text"]))

    print("THE 20 BEST DISCOVERIES\n")
    for r in sorted(results, key=interest, reverse=True)[:20]:
        mark = "OK " if r["correct"] else "MISS"
        print(f"[{mark}] id={r['token_id']} rank={r['rank']} {r['byte_len']}B  {r['repr']}")
        print(f"        {r['note']}  |  {''.join(r['codepoints'][:8])}")
        if not r["correct"]:
            print(f"        got: {r['got']!r}")
        print()

    for cat in ["unicode", "symbol", "code", "artifact"]:
        sub = [r for r in results if r["category"] == cat]
        print(f"{cat:9s} {sum(r['correct'] for r in sub)}/{len(sub)}")


if __name__ == "__main__":
    main()
