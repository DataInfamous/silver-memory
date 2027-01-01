"""Copy the word lists and instructions from cognitive_throttle.py to words.js.

The lesson page runs in a browser, so policy.js repeats the tutor's decision
steps in JavaScript. Everything that is only text comes from the Python file.
After editing a phrase list or a move's instruction, run:

    python lesson/sync_words.py
    python tests/test_lesson_page.py    # checks that both versions agree
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

import cognitive_throttle as ct  # noqa: E402

PHRASES = ["TIRED_PHRASES", "STALL_PHRASES", "FRUSTRATION_PHRASES",
           "ATTEMPT_MARKERS", "TIME_PRESSURE_PHRASES", "REPEAT_PHRASES",
           "LEVER_HOLD_PHRASES", "BACK_TO_NORMAL_PHRASES", "OWN_IDEA_PHRASES",
           "PH_ANALYSIS_MARKERS", "PH_CHECK_MARKERS", "PITFALLS"]
PATTERNS = ["NO_ANSWER_RE", "WANTS_ANSWER_RE", "LOOKUP_RE", "OTHER_WAY_RE"]


def words_js() -> str:
    words = {name: getattr(ct, name) for name in PHRASES}
    words.update({name: getattr(ct, name).pattern for name in PATTERNS})
    words["KIND_REQUESTS"] = {kind.name: phrases for kind, phrases
                              in ct.KIND_REQUESTS.items()}
    words["EXPLAIN"] = {kind.name: kind.value for kind in ct.Explain}
    words["MOVES"] = {move.name: move.value for move in ct.Move}
    words["LADDER"] = [move.name for move in ct.SUPPORT_LADDER]
    words["REVEALING"] = [move.name for move in ct.REVEALING_MOVES]
    return ("// Made by sync_words.py. Edit cognitive_throttle.py instead.\n"
            "const WORDS = " + json.dumps(words, indent=1) + ";\n")


if __name__ == "__main__":
    with open(os.path.join(HERE, "words.js"), "w", encoding="utf-8") as f:
        f.write(words_js())
    print("wrote lesson/words.js")
