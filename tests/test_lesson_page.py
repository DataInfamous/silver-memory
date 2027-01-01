"""Checks that the lesson page's JavaScript tutor matches the Python tutor.

Runs 300 random lessons through both and compares every decision. Needs Node.

    python tests/test_lesson_page.py
"""

import json
import os
import random
import shutil
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
LESSON = os.path.join(ROOT, "lesson")
sys.path.insert(0, ROOT)
sys.path.insert(0, LESSON)

from cognitive_throttle import Assessment, CognitiveThrottle  # noqa: E402
from sync_words import words_js  # noqa: E402

MESSAGES = [
    "Does K-means always find the same clusters?", "3", "the distance is 5",
    "Does k-means always find the same groups?", "I don\u2019t get it", "ugh",
    "I thought it through", "I got 9 = 3 x 3", "brain is broke, but dont give answer",
    "just tell me", "tell me the answer", "don't just tell me", "no answers please",
    "this is due in 20 minutes", "What is a centroid?", "What is the answer?",
    "What is the distance from (0,0) to (3,4)?", "shift down", "shift up",
    "shift up for this conversation", "shift down, until i say", "back to normal",
    "I don't know where to start", "can you draw it?", "show me code",
    "what if we start at random?", "I did it another way", "explain it another way",
    "I kept testing until it was significant", "I ran a Cox model",
    "I ran a Cox model and checked the assumption", "where you start kinda matters",
    "can you repeat that", "correlation causes it, worked for me", "", "I'm exhausted",
]

NODE = """
const fs = require("fs"), [dir, lessons] = [process.argv[1], process.argv[2]];
const code = ["words.js", "policy.js"]
  .map(f => fs.readFileSync(dir + "/" + f, "utf8")).join("\\n");
const api = new Function(code + "; return {newLearner, decide, instructions};")();
console.log(JSON.stringify(JSON.parse(fs.readFileSync(lessons, "utf8")).map(l => {
  const s = api.newLearner(l.graded);
  return l.turns.map(([m, a]) => {
    const d = api.decide(s, m, a);
    return [d.move, d.why, d.stage, d.explainWith, d.pitfalls, api.instructions(d)];
  });
})));
"""


def test_word_lists_are_in_sync():
    with open(os.path.join(LESSON, "words.js"), encoding="utf-8") as f:
        assert f.read() == words_js(), "run: python lesson/sync_words.py"


def test_both_tutors_make_the_same_decisions():
    import tempfile
    if not shutil.which("node"):
        print("SKIPPED: this check needs Node")
        return
    rng = random.Random(1)
    lessons = [{"graded": rng.random() < 0.2,
                "turns": [[rng.choice(MESSAGES), rng.choice(list(Assessment)).value]
                          for _ in range(15)]} for _ in range(300)]
    with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
        json.dump(lessons, f)
        f.flush()
        out = subprocess.run(["node", "-e", NODE, LESSON, f.name],
                             capture_output=True, text=True, check=True).stdout
    for lesson, js_turns in zip(lessons, json.loads(out)):
        tutor = CognitiveThrottle(graded=lesson["graded"])
        for (message, judged), js in zip(lesson["turns"], js_turns):
            d = tutor.decide(message, Assessment(judged))
            py = [d.move.name, d.why, d.stage.value, d.explain_with.name,
                  d.pitfalls, d.instructions()]
            assert py == js, f"{message!r} [{judged}]\n{py}\n{js}"


if __name__ == "__main__":
    for test in (test_word_lists_are_in_sync,
                 test_both_tutors_make_the_same_decisions):
        test()
        print(f"PASS {test.__name__}")
