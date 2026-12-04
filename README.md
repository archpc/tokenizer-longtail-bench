# tokenizer-longtail-bench

Probe the weird end of a public BPE merge table and measure whether a model can
copy those tokens back byte-for-byte.

This repository studies `o200k_base` (the public OpenAI tokenizer used by GPT-4o
and successors): which single tokens sit at the far end of the merge table, what
they look like, and how reliably a model reproduces them under different prompt
framings.

**Headline result:** DeepSeek V4.1 Flash reproduced **48/50** hand-picked
long-tail tokens exactly, byte-for-byte. Both misses dropped a leading space and
are attributable to sampling variance inside the prompt envelope. See
[`REPORT.md`](REPORT.md) for the full table and analysis.

## Scope and caveats

- Token "rank" here is **position in the `o200k_base` merge table**, not corpus
  frequency. High rank means the merge happens late.
- Everything is a fact about a **public tokenizer**. None of it is evidence about
  any private GPT vocabulary: the same token text in another tokenizer would be a
  different merge-table artifact with a different rank.
- The reported model result is a snapshot, not a benchmark leaderboard. The
  reproduction scripts call a model through `hermes chat`; they are not part of
  the offline test suite.

## Files

| path | purpose |
|---|---|
| `explore.py` | dump interesting buckets of single-token strings |
| `select_tokens.py` | deterministic selection of 100 long-tail tokens + 20 controls → `tokens.json` |
| `curiosity.py` | run 50 curated tokens through DeepSeek and score exact matches → `results50.json` |
| `probe.py` | compare delimiter vs plain output framing for two leading-space tokens |
| `prompts.py` | prompt families and byte-exact scoring helpers |
| `make_report.py` | render `REPORT.md` from `results50.json` |
| `tokens.json` | full deterministic selection output (100 long-tail + 20 controls) |
| `tokens50.json` | the 50 curated tokens used for the model test |
| `results50.json` | per-token model responses, scores, and latencies |
| `top20.txt` | human-readable top-20 summary |

## Reproduce

```sh
cd tokenizer-longtail-bench
uv run python explore.py        # inspect buckets (downloads o200k_base on first use)
uv run python select_tokens.py  # regenerate tokens.json
uv run python make_report.py    # regenerate REPORT.md from results50.json
```

The model-backed scripts make network/model calls and need a configured `hermes`
CLI:

```sh
uv run python curiosity.py      # 50 tokens -> DeepSeek -> results50.json
uv run python probe.py          # delimiter vs plain-output probe
```

`select_tokens.py`, `explore.py`, and `make_report.py` are deterministic given
the same `tiktoken` version and encoding. `curiosity.py` and `probe.py` are
sampling experiments and will not reproduce identical model text every run.

## Offline checks

The data-integrity and selection-logic tests use only the Python standard library
plus an installed `tiktoken` (no encoding download, no model calls):

```sh
uv run python -m unittest discover -s tests -p 'test_*.py'
```

## Data format

`tokens.json` is a JSON object with `encoding`, `n_mergeable_ranks`,
`n_special_tokens`, `max_token_value`, `eligible_count`, and two lists:
`longtail` (100 entries) and `controls` (20 entries). Each entry records
`token_id`, `rank`, `bytes_hex`, `byte_len`, UTF-8 validity, single-token
round-trip status, `text`, `repr`, and codepoints.

`results50.json` adds `batch`, `expected`, `got`, `correct`, `latency_s`, and the
raw model response for each of the 50 curated tokens.
