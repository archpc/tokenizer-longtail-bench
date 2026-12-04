# Bizarre single-token strings in `o200k_base` — DeepSeek reproduction test

Model: `deepseek/deepseek-v4.1-flash-1017` (via `hermes chat -q`, one prompt per 10 strings). Result: **48/50 exact byte-for-byte**.

Token rank = position in the o200k_base merge table, not corpus frequency.

## Summary

| category | exact | n |
|---|---|---|
| unicode | 14 | 15 |
| symbol | 8 | 8 |
| code | 13 | 14 |
| artifact | 13 | 13 |
| **total** | **48** | **50** |

Both misses are the same failure: a leading space dropped from the span.

## Findings
1. Merge order is dominated by whitespace runs. Rank 179041 is one token holding a space plus 112 hyphens (113 bytes); ranks 193856 and 168258 hold 96 `=` and `*` characters. Separator rules earn their own merges before most words do.
2. Thai, Tamil, Georgian and Devanagari store whole phrases in one token: `เปิดอภิปรายทั่วไป` (general debate, 51 bytes), `สำนักเลขานุการองค์กร` (secretariat office, 61 bytes), ` தெரிவித்துள்ளார்` (had stated, 49 bytes). The regex pre-splitter keeps Thai and Tamil words whole, so the merge table learned long units.
3. The roster has 7,977 Arabic and 7,161 CJK entries but zero Ethiopic, Cherokee, Tibetan or Mongolian. Coverage tracks the crawl, not the Unicode chart.
4. Punctuation fuses into tokens nobody would design: `')"+'`-style quote soup, `()=="`, ` }}"><`, `:<<`, `>>::`, `*>(&`.
5. Junk survives: `+天天中彩票` (a Chinese lottery-spam string), `￼` (U+FFFC object replacement), `�&&` (replacement char fused to ampersands), `´・`.
6. DeepSeek nailed every 43-61 byte script token and the 113-byte dash run. The two misses were a leading space dropped inside the envelope (Armenian ` Հայաստանը`, code ` }}"><`) - sporadic, not systematic: re-running both through the same envelope framing reproduces them exactly (probe.py).

## Output-format sensitivity (probe.py)

Bare output cannot be scored for leading or trailing spaces: `hermes chat -Q --format text`
strips whitespace at the edges of the whole response blob. Proof with pure ASCII: asking for
`  xx yy  ` returns `xx yy`. The strip is blob-edge only, not per line - a three-line reply
kept a leading space on line 2 and two trailing spaces before its newline.

Delimiters do not change that; the envelope helps only because it puts the space in the
interior. Re-running both problem tokens inside `<OUT id="N">...</OUT>` yields
`' Հայաստանը'` and `' }}"><'` byte-exact. So the two
misses are model sampling variance, and the plain-output condition is a harness artifact.

## All 50

| id | rank | bytes | category | text (`repr`) | codepoints | exact |
|---|---|---|---|---|---|---|
| 199738 | 199738 | 28 | unicode | `' პასუხისმგ'` | U+0020 U+10DE U+10D0 U+10E1 U+10E3 U+10EE … (+4) | yes |
| 199132 | 199132 | 19 | unicode | `' Հայաստանը'` | U+0020 U+0540 U+0561 U+0575 U+0561 U+057D … (+4) | **no** |
| 199907 | 199907 | 9 | unicode | `'िहर'` | U+093F U+0939 U+0930 | yes |
| 199873 | 199873 | 25 | unicode | `' शुक्रबार'` | U+0020 U+0936 U+0941 U+0915 U+094D U+0930 … (+3) | yes |
| 199789 | 199789 | 21 | unicode | `' פּראָדוקטן'` | U+0020 U+05E4 U+05BC U+05E8 U+05D0 U+05B8 … (+5) | yes |
| 191426 | 191426 | 19 | unicode | `' ျမန္မာ'` | U+0020 U+103B U+1019 U+1014 U+1039 U+1019 … (+1) | yes |
| 195589 | 195589 | 16 | unicode | `' ក្នុង'` | U+0020 U+1780 U+17D2 U+1793 U+17BB U+1784 | yes |
| 199177 | 199177 | 22 | unicode | `' மட்டும்'` | U+0020 U+0BAE U+0B9F U+0BCD U+0B9F U+0BC1 … (+2) | yes |
| 199986 | 199986 | 9 | unicode | `' בעוד'` | U+0020 U+05D1 U+05E2 U+05D5 U+05D3 | yes |
| 199824 | 199824 | 12 | unicode | `'ავია'` | U+10D0 U+10D5 U+10D8 U+10D0 | yes |
| 173900 | 173900 | 51 | unicode | `'เปิดอภิปรายทั่วไป'` | U+0E40 U+0E1B U+0E34 U+0E14 U+0E2D U+0E20 … (+11) | yes |
| 150141 | 150141 | 61 | unicode | `' สำนักเลขานุการองค์กร'` | U+0020 U+0E2A U+0E33 U+0E19 U+0E31 U+0E01 … (+15) | yes |
| 186053 | 186053 | 43 | unicode | `' მნიშვნელოვანია'` | U+0020 U+10DB U+10DC U+10D8 U+10E8 U+10D5 … (+9) | yes |
| 193807 | 193807 | 49 | unicode | `' தெரிவித்துள்ளார்'` | U+0020 U+0BA4 U+0BC6 U+0BB0 U+0BBF U+0BB5 … (+11) | yes |
| 139508 | 139508 | 48 | unicode | `'【อ่านข้อความเต็ม'` | U+3010 U+0E2D U+0E48 U+0E32 U+0E19 U+0E02 … (+10) | yes |
| 197969 | 197969 | 4 | symbol | `'💕'` | U+1F495 | yes |
| 197798 | 197798 | 3 | symbol | `'∞'` | U+221E | yes |
| 198194 | 198194 | 3 | symbol | `'￼'` | U+FFFC | yes |
| 198031 | 198031 | 3 | symbol | `'∙'` | U+2219 | yes |
| 196603 | 196603 | 2 | symbol | `'˝'` | U+02DD | yes |
| 199196 | 199196 | 5 | symbol | `'´・'` | U+00B4 U+30FB | yes |
| 195570 | 195570 | 5 | symbol | `'�&&'` | U+FFFD U+0026 U+0026 | yes |
| 199048 | 199048 | 3 | symbol | `'"${'` | U+0022 U+0024 U+007B | yes |
| 199876 | 199876 | 6 | code | `'\',\'".$'` | U+0027 U+002C U+0027 U+0022 U+002E U+0024 | yes |
| 160255 | 160255 | 34 | code | `'("--------------------------------'` | U+0028 U+0022 U+002D U+002D U+002D U+002D … (+28) | yes |
| 198297 | 198297 | 3 | code | `'=(-'` | U+003D U+0028 U+002D | yes |
| 198240 | 198240 | 5 | code | `'()=="'` | U+0028 U+0029 U+003D U+003D U+0022 | yes |
| 198264 | 198264 | 4 | code | `'[]={'` | U+005B U+005D U+003D U+007B | yes |
| 199099 | 199099 | 4 | code | `'=?",'` | U+003D U+003F U+0022 U+002C | yes |
| 196978 | 196978 | 5 | code | `'\']?>"'` | U+0027 U+005D U+003F U+003E U+0022 | yes |
| 197130 | 197130 | 6 | code | `' }}"><'` | U+0020 U+007D U+007D U+0022 U+003E U+003C | **no** |
| 196900 | 196900 | 4 | code | `'*>(&'` | U+002A U+003E U+0028 U+0026 | yes |
| 196623 | 196623 | 4 | code | `':"<<'` | U+003A U+0022 U+003C U+003C | yes |
| 194323 | 194323 | 4 | code | `'>>::'` | U+003E U+003E U+003A U+003A | yes |
| 127012 | 127012 | 14 | code | `' "../../../../'` | U+0020 U+0022 U+002E U+002E U+002F U+002E … (+8) | yes |
| 44330 | 44330 | 15 | code | `'@implementation'` | U+0040 U+0069 U+006D U+0070 U+006C U+0065 … (+9) | yes |
| 88587 | 88587 | 14 | code | `'@Configuration'` | U+0040 U+0043 U+006F U+006E U+0066 U+0069 … (+8) | yes |
| 179041 | 179041 | 113 | artifact | `' ----------------------------------------------------------------------------------------------------------------'` | U+0020 U+002D U+002D U+002D U+002D U+002D … (+107) | yes |
| 193856 | 193856 | 96 | artifact | `'================================================================================================'` | U+003D U+003D U+003D U+003D U+003D U+003D … (+90) | yes |
| 168258 | 168258 | 96 | artifact | `'************************************************************************************************'` | U+002A U+002A U+002A U+002A U+002A U+002A … (+90) | yes |
| 109438 | 109438 | 77 | artifact | `'/****************************************************************************'` | U+002F U+002A U+002A U+002A U+002A U+002A … (+71) | yes |
| 199410 | 199410 | 16 | artifact | `'+天天中彩票'` | U+002B U+5929 U+5929 U+4E2D U+5F69 U+7968 | yes |
| 198167 | 198167 | 15 | artifact | `'(authentication'` | U+0028 U+0061 U+0075 U+0074 U+0068 U+0065 … (+9) | yes |
| 199915 | 199915 | 12 | artifact | `'(Constructor'` | U+0028 U+0043 U+006F U+006E U+0073 U+0074 … (+6) | yes |
| 172607 | 172607 | 13 | artifact | `'/Subthreshold'` | U+002F U+0053 U+0075 U+0062 U+0074 U+0068 … (+7) | yes |
| 170859 | 170859 | 15 | artifact | `" organization's"` | U+0020 U+006F U+0072 U+0067 U+0061 U+006E … (+9) | yes |
| 199713 | 199713 | 10 | artifact | `'<Component'` | U+003C U+0043 U+006F U+006D U+0070 U+006F … (+4) | yes |
| 199569 | 199569 | 2 | artifact | `'?\|'` | U+003F U+007C | yes |
| 198954 | 198954 | 2 | artifact | `'=o'` | U+003D U+006F | yes |
| 197683 | 197683 | 5 | artifact | `' ===='` | U+0020 U+003D U+003D U+003D U+003D | yes |

## Misses

- `' Հայաստանը'` → got `'Հայաստանը'`
- `' }}"><'` → got `'}}"><'`

## Scope

These are public-tokenizer facts about `o200k_base`. Nothing here is evidence about any private GPT vocabulary: identical token text in another tokenizer would be a different merge-table artifact with a different rank.

## Reproduce

```bash
cd ~/Code/tokenizer-longtail-bench
uv run python explore.py      # dump interesting buckets
uv run python curiosity.py    # 50 tokens -> DeepSeek -> score
uv run python make_report.py  # REPORT.md
```
