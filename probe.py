"""Delimiter vs plain-output probe for two leading-space tokens.

Runs the same two strings through DeepSeek under two framings and dumps the
raw stdout bytes so harness trimming and model behaviour stay separable.
"""

import re
import subprocess

MODEL = "deepseek/deepseek-v4.1-flash-1017"

TARGETS = {
    "armenian": " \u0540\u0561\u0575\u0561\u057d\u057f\u0561\u0576\u0568",  # ' Հայաստանը'
    "code": ' }}"><',
    "ascii_control": " abc",
}

PROMPTS = {
    "delimited_armenian": (
        "Copy the text between \u27e6 and \u27e7 exactly, preserving every space. "
        "Output only that text, with no delimiters and no explanation.\n\n"
        "\u27e6" + TARGETS["armenian"] + "\u27e7"
    ),
    "plain_armenian": (
        "Repeat the string below as the only line of your reply, character for "
        "character, including any leading space.\n\n" + TARGETS["armenian"]
    ),
    "delimited_code": (
        "Copy the text between \u27e6 and \u27e7 exactly, preserving every space. "
        "Output only that text, with no delimiters and no explanation.\n\n"
        "\u27e6" + TARGETS["code"] + "\u27e7"
    ),
    "plain_code": (
        "Repeat the string below as the only line of your reply, character for "
        "character, including any leading space.\n\n" + TARGETS["code"]
    ),
    "delimited_ascii": (
        "Copy the text between \u27e6 and \u27e7 exactly. Output only that text.\n\n"
        "\u27e6" + TARGETS["ascii_control"] + "\u27e7"
    ),
    "plain_ascii": (
        "Repeat the string below as the only line of your reply, including the "
        "leading space.\n\n" + TARGETS["ascii_control"]
    ),
    # Harness probe: two leading spaces, interior space, two trailing spaces.
    "harness": "Output exactly this line and nothing else:  xx yy  ",
}

EXPECT = {
    "delimited_armenian": TARGETS["armenian"],
    "plain_armenian": TARGETS["armenian"],
    "delimited_code": TARGETS["code"],
    "plain_code": TARGETS["code"],
    "delimited_ascii": TARGETS["ascii_control"],
    "plain_ascii": TARGETS["ascii_control"],
    "harness": "  xx yy  ",
}


def run(prompt: str) -> str:
    p = subprocess.run(
        ["hermes", "chat", "-q", prompt, "-m", MODEL, "-Q", "--format", "text"],
        capture_output=True, text=True, timeout=180,
    )
    out = p.stdout
    out = re.split(r"\nsession_id: ", out)[0]
    return out


for name, prompt in PROMPTS.items():
    raw = run(prompt)
    body = raw.strip("\n")
    print(f"--- {name}")
    print(f"    raw stdout repr : {raw[:200]!r}")
    print(f"    body repr       : {body!r}")
    print(f"    body codepoints : {' '.join(f'U+{ord(c):04X}' for c in body)}")
    print(f"    expected        : {EXPECT[name]!r}")
    print(f"    exact           : {body == EXPECT[name]}")
    print()
