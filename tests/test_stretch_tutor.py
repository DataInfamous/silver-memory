"""Tests for stretch_tutor.py.

Runnable two ways:
    python -m pytest tests/
    python tests/test_stretch_tutor.py   (no pytest needed)
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from stretch_tutor import (  # noqa: E402
    REVEALING_MOVES,
    Assessment,
    Explain,
    Move,
    Stage,
    StretchTutor,
)

QUESTION = "Does K-means always find the same clusters?"


def started(**options):
    """A tutor that has already heard the learner's question."""
    tutor = StretchTutor(**options)
    tutor.respond_to(QUESTION)
    return tutor


# --- thinking is the default ----------------------------------------------

def test_the_throttle_table_still_drives_the_move():
    cases = {
        QUESTION: Move.ASK,
        "I don't get clusters at all": Move.SMALLER_STEP,
        "I tried it twice and I don't get it": Move.HINT,
        "I ran it twice and got two groups": Move.CHECK_WORK,
    }
    for message, move in cases.items():
        assert StretchTutor().respond_to(message).move is move, message


def test_tired_gets_rest_not_the_answer():
    d = started().respond_to("brain is broke, but dont give answer")
    assert d.move is Move.REST


def test_everyday_phrases_are_not_read_as_tired_or_frustrated():
    for message in ["The distance can not be negative", "I'm done with step 2",
                    "I thought it through"]:
        d = started().respond_to(message)
        assert d.move not in (Move.REST, Move.HINT, Move.SMALLER_STEP), message


def test_deadline_gets_strong_help_not_the_answer():
    assert started().respond_to("this is due in 20 minutes").move \
        is Move.WORKED_EXAMPLE


def test_answer_is_shared_only_on_the_second_request():
    t = started()
    assert t.respond_to("just tell me").move is Move.WORKED_EXAMPLE
    d = t.respond_to("please just tell me the answer")
    assert d.move is Move.SHARE_ANSWER
    assert d.stage is Stage.OWN_WORDS      # and understanding is checked after


def test_refusing_the_answer_is_not_asking_for_it():
    t = started()
    t.respond_to("just tell me")
    for message in ["don't give me the answer", "No answers please",
                    "don\u2019t just tell me"]:
        assert t.respond_to(message).move not in REVEALING_MOVES, message
    assert t.respond_to("ok, just tell me").move is Move.WORKED_EXAMPLE


def test_graded_work_never_reveals_anything():
    t = started(graded=True)
    for message in ["just tell me"] * 4 + ["What is a centroid?",
                                           "What is the answer?"]:
        assert t.respond_to(message).move not in REVEALING_MOVES, message


def test_facts_are_given_but_exercises_are_not():
    assert started().respond_to("What is a centroid?").move is Move.GIVE_FACT
    for message in ["What is the answer to question 3?",
                    "What is the distance from (0,0) to (3,4)?"]:
        assert started().respond_to(message).move not in REVEALING_MOVES


def test_instructions_guard_the_answer():
    t = started()
    guard = "Do not reveal any answer"
    assert guard in t.respond_to("just tell me").instructions()
    assert guard not in t.respond_to("just tell me").instructions()


# --- meeting them where they are --------------------------------------------

def test_a_new_kind_of_explanation_when_one_does_not_land():
    t = started()
    seen = [t.respond_to(f"I don't get part {n}").explain_with
            for n in ("one", "two", "three")]
    assert seen == [Explain.PICTURE, Explain.COMPARISON, Explain.CODE]
    assert t.respond_to("still confused").explain_with is not Explain.CODE


def test_learner_can_ask_for_a_kind():
    assert started().respond_to("can you draw it?").explain_with \
        is Explain.PICTURE


def test_next_problem_starts_with_what_worked():
    t = started()
    t.respond_to("can you show me code?")
    t.respond_to("3", Assessment.RIGHT_STEP)
    t.new_problem()
    assert t.respond_to("How do I pick K?").explain_with is Explain.CODE


def test_two_misses_show_the_method_and_one_gets_a_hint():
    t = started()
    assert t.respond_to("9", Assessment.WRONG).move is Move.HINT
    assert t.respond_to("6", Assessment.WRONG).move is Move.WORKED_EXAMPLE


def test_similar_fill_in_answers_are_not_repeats():
    t = started()
    t.respond_to("the distance is 3", Assessment.RIGHT_STEP)
    d = t.respond_to("the distance is 5", Assessment.RIGHT_STEP)
    assert d.move is Move.NEXT_STEP
    assert d.explain_with is Explain.TINY_EXAMPLE


def test_levers_never_reach_the_answer():
    t = started()
    for _ in range(6):
        d = t.respond_to("shift down")
    assert d.move is Move.WORKED_EXAMPLE
    assert t.respond_to("shift up").move is Move.SMALLER_STEP


def test_held_lever_lasts_until_back_to_normal():
    t = StretchTutor()
    t.respond_to("shift down for this conversation")
    assert t.respond_to("How do I pick K?").move is Move.HINT
    t.respond_to("back to normal")
    assert t.respond_to("And the scaling part?").move is Move.ASK


# --- divergent thinking ------------------------------------------------------

def test_a_different_path_is_explored_not_corrected():
    t = started()
    t.respond_to("9", Assessment.WRONG)
    d = t.respond_to("I'd sort the points by angle", Assessment.DIFFERENT_PATH)
    assert d.move is Move.EXPLORE
    # It also clears the miss count, so one later miss is just one miss.
    assert t.respond_to("7", Assessment.WRONG).move is Move.HINT


def test_what_if_is_noticed_without_a_judgment():
    assert started().respond_to("What if we start at random?").move \
        is Move.EXPLORE


# --- checking understanding ---------------------------------------------------

def reached_answer():
    t = started()
    d = t.respond_to("the starting centers change it", Assessment.RIGHT_ANSWER)
    assert d.move is Move.ASK_OWN_WORDS
    return t


def test_clumsy_wording_still_moves_on_to_the_new_case():
    d = reached_answer().respond_to("where you start kinda matters")
    assert d.move is Move.ASK_NEW_CASE


def test_the_new_case_decides():
    t = reached_answer()
    t.respond_to("where you start kinda matters")
    d = t.respond_to("same groups every time", Assessment.WRONG)
    assert (d.move, d.stage) == (Move.HINT, Stage.NEW_CASE)
    d = t.respond_to("one part done", Assessment.RIGHT_STEP)
    assert (d.move, d.stage) == (Move.NEXT_STEP, Stage.NEW_CASE)
    d = t.respond_to("it could change", Assessment.RIGHT_ANSWER)
    assert (d.move, d.stage) == (Move.WRAP_UP, Stage.UNDERSTOOD)


def test_a_break_does_not_skip_a_check():
    t = started()
    d = t.respond_to("it depends on the start. I'm exhausted",
                     Assessment.RIGHT_ANSWER)
    assert d.move is Move.REST
    assert t.respond_to("ok I'm back").move is Move.ASK_OWN_WORDS


def test_a_new_problem_starts_after_understanding():
    t = reached_answer()
    t.respond_to("where you start kinda matters")
    t.respond_to("it could change", Assessment.RIGHT_ANSWER)
    assert t.respond_to("How do I pick K?").stage is Stage.WORKING


if __name__ == "__main__":
    tests = [(name, fn) for name, fn in sorted(globals().items())
             if name.startswith("test_") and callable(fn)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS {name}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {name}: {e}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
