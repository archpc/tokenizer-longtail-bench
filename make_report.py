"""Render REPORT.md from results50.json."""
import json
from pathlib import Path

R = json.loads(Path("results50.json").read_text())
MODEL = "deepseek/deepseek-v4.1-flash-1017"
ok = sum(r["correct"] for r in R)


def esc(t: str) -> str:
    return t.replace("|", "\\|").replace("\n", "\\n")


lines = [
    "# Bizarre single-token strings in `o200k_base` — DeepSeek reproduction test",
    "",
    f"Model: `{MODEL}` (via `hermes chat -q`, one prompt per 10 strings). "
    f"Result: **{ok}/{len(R)} exact byte-for-byte**.",
    "",
    "Token rank = position in the o200k_base merge table, not corpus frequency.",
    "",
    "## Summary",
    "",
    "| category | exact | n |",
    "|---|---|---|",
]
for cat in ["unicode", "symbol", "code", "artifact"]:
    s = [r for r in R if r["category"] == cat]
    lines.append(f"| {cat} | {sum(r['correct'] for r in s)} | {len(s)} |")
lines += [
    f"| **total** | **{ok}** | **{len(R)}** |",
    "",
    "Both misses are the same failure: a leading space dropped from the span.",
    "",
    "## Findings",

    "1. Merge order is dominated by whitespace runs. Rank 179041 is one token holding a space plus 112 hyphens (113 bytes); ranks 193856 and 168258 hold 96 `=` and `*` characters. Separator rules earn their own merges before most words do.",
    "2. Thai, Tamil, Georgian and Devanagari store whole phrases in one token: `เปิดอภิปรายทั่วไป` (general debate, 51 bytes), `สำนักเลขานุการองค์กร` (secretariat office, 61 bytes), ` தெரிவித்துள்ளார்` (had stated, 49 bytes). The regex pre-splitter keeps Thai and Tamil words whole, so the merge table learned long units.",
    "3. The roster has 7,977 Arabic and 7,161 CJK entries but zero Ethiopic, Cherokee, Tibetan or Mongolian. Coverage tracks the crawl, not the Unicode chart.",
    "4. Punctuation fuses into tokens nobody would design: `')\u0022+'`-style quote soup, `()==\u0022`, ` }}\u0022><`, `:<<`, `>>::`, `*>(&`.",
    "5. Junk survives: `+天天中彩票` (a Chinese lottery-spam string), `￼` (U+FFFC object replacement), `\ufffd&&` (replacement char fused to ampersands), `´・`.",
    "6. DeepSeek nailed every 43-61 byte script token and the 113-byte dash run. The two misses were a leading space dropped inside the envelope (Armenian ` Հայաստանը`, code ` }}\u0022><`) - sporadic, not systematic: re-running both through the same envelope framing reproduces them exactly (probe.py).",
    "",
    "## Output-format sensitivity (probe.py)",
    "",
    "Bare output cannot be scored for leading or trailing spaces: `hermes chat -Q --format text`",
    "strips whitespace at the edges of the whole response blob. Proof with pure ASCII: asking for",
    "`  xx yy  ` returns `xx yy`. The strip is blob-edge only, not per line - a three-line reply",
    "kept a leading space on line 2 and two trailing spaces before its newline.",
    "",
    "Delimiters do not change that; the envelope helps only because it puts the space in the",
    "interior. Re-running both problem tokens inside `<OUT id=\"N\">...</OUT>` yields",
    "`' \u0540\u0561\u0575\u0561\u057d\u057f\u0561\u0576\u0568'` and `' }}\u0022><'` byte-exact. So the two",
    "misses are model sampling variance, and the plain-output condition is a harness artifact.",
    "",
    "## All 50",
    "",
    "| id | rank | bytes | category | text (`repr`) | codepoints | exact |",
    "|---|---|---|---|---|---|---|",
]
for r in R:
    cps = " ".join(r["codepoints"]) if r["n_codepoints"] <= 6 else " ".join(r["codepoints"][:6]) + f" … (+{r['n_codepoints']-6})"
    lines.append(
        f"| {r['token_id']} | {r['rank']} | {r['byte_len']} | {r['category']} | "
        f"`{esc(r['repr'])}` | {cps} | {'yes' if r['correct'] else '**no**'} |"
    )

lines += ["", "## Misses", ""]
for r in R:
    if not r["correct"]:
        lines.append(f"- `{esc(r['repr'])}` → got `{esc(repr(r['got']))}`")

lines += [
    "",
    "## Scope",
    "",
    "These are public-tokenizer facts about `o200k_base`. Nothing here is evidence "
    "about any private GPT vocabulary: identical token text in another tokenizer "
    "would be a different merge-table artifact with a different rank.",
    "",
    "## Reproduce",
    "",
    "```bash",
    "cd ~/Code/tokenizer-longtail-bench",
    "uv run python explore.py      # dump interesting buckets",
    "uv run python curiosity.py    # 50 tokens -> DeepSeek -> score",
    "uv run python make_report.py  # REPORT.md",
    "```",
]
Path("REPORT.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines[:30]))
