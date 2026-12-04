"""Surface interesting single-token strings from o200k_base for manual curation."""
import unicodedata, collections, tiktoken

enc = tiktoken.get_encoding("o200k_base")

def ok(tok, tid):
    try:
        s = tok.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if len(tok) < 2 or not s or s.isspace():
        return None
    for ch in s:
        if unicodedata.category(ch) in {"Cc", "Cf", "Zl", "Zp", "Cs", "Co"}:
            return None
    if enc.encode(s, disallowed_special=()) != [tid]:
        return None
    if enc.decode_single_token_bytes(tid) != tok:
        return None
    return s

rows = []
for tok, tid in enc._mergeable_ranks.items():
    s = ok(tok, tid)
    if s is not None:
        rows.append((tid, s, len(tok)))

print("eligible", len(rows))

def show(title, items, n=40):
    print("\n###", title, len(items))
    for tid, s, bl in items[:n]:
        print(f"{tid}\t{bl}\t{unicodedata.name(s[0],'?')}\t{s!r}")

# longest
reps = [r for r in rows if len(set(r[1])) >= 2]
show("longest non-repetitive by byte length", sorted(reps, key=lambda r: (-r[2], -r[0])), 50)
# code-ish
code_chars = set("(){}[]<>:;=+-*/\\|&%$#@!?^~`'\"")
import re as _re
def boring(s):
    t = s.strip()
    return len(t) > 3 and len(set(t)) <= 2
codey = [r for r in rows if any(c in code_chars for c in r[1]) and r[2] >= 3 and not boring(r[1])]
show("code fragments (>=3 bytes)", sorted(codey, key=lambda r: (-r[2], -r[0])), 70)
# symbols / emoji
sym = [r for r in rows if any(unicodedata.category(c) in {"So","Sm","Sk","Sc"} for c in r[1])]
show("symbols/emoji", sorted(sym, key=lambda r: -r[0]), 60)
# script buckets
def script(ch):
    try:
        return unicodedata.name(ch).split()[0]
    except ValueError:
        return "UNK"
buckets = collections.defaultdict(list)
for r in rows:
    s = r[1]
    if all(ord(c) < 128 for c in s):
        continue
    buckets[script(s.strip()[0] if s.strip() else s[0])].append(r)
print("\n### rare-script bucket sizes")
for k, v in sorted(buckets.items(), key=lambda kv: -len(kv[1])):
    print(f"{k}\t{len(v)}")
for k in sorted(buckets, key=lambda k: len(buckets[k])):
    if 1 <= len(buckets[k]) <= 400:
        show(f"script {k}", sorted(buckets[k], key=lambda r: -r[0]), 8)
