"""Tests for cognitive_throttle.py.

Runnable two ways:
    python -m pytest tests/
    python tests/test_cognitive_throttle.py   (no pytest needed)
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cognitive_throttle import (  # noqa: E402
    REVEALING_MOVES,
    Assessment,
    Explain,
    Move,
    Stage,
    CognitiveThrottle,
    cab_interpretation,
    flag_pitfalls,
    triage,
)

QUESTION = "Does K-means always find the same clusters?"


def started(**options):
    """A tutor that has already heard the learner's question."""
    tutor = CognitiveThrottle(**options)
    tutor.decide(QUESTION)
    return tutor


# --- thinking is the default ----------------------------------------------

def test_triage_table():
    assert triage(False, False) is Move.ASK
    assert triage(False, True) is Move.SMALLER_STEP
    assert triage(True, True) is Move.HINT
    assert triage(True, False) is Move.CHECK_WORK


def test_the_table_drives_the_move():
    cases = {
        QUESTION: Move.ASK,
        "I don't get clusters at all": Move.SMALLER_STEP,
        "I tried it twice and I don't get it": Move.HINT,
        "I ran it twice and got two groups": Move.CHECK_WORK,
    }
    for message, move in cases.items():
        assert CognitiveThrottle().decide(message).move is move, message


def test_tired_gets_rest_not_the_answer():
    d = started().decide("brain is broke, but dont give answer")
    assert d.move is Move.REST


def test_everyday_phrases_are_not_read_as_tired_or_frustrated():
    for message in ["The distance can not be negative", "I'm done with step 2",
                    "I thought it through"]:
        d = started().decide(message)
        assert d.move not in (Move.REST, Move.HINT, Move.SMALLER_STEP), message


def test_repeated_question_gets_a_different_kind_of_help():
    d = started().decide(QUESTION)
    assert d.move is Move.SMALLER_STEP
    assert d.explain_with is Explain.PICTURE


def test_not_knowing_where_to_start_gets_structure():
    d = CognitiveThrottle().decide("I don't know where to start on joins")
    assert d.move is Move.SMALLER_STEP


def test_deadline_gets_strong_help_not_the_answer():
    assert started().decide("this is due in 20 minutes").move \
        is Move.WORKED_EXAMPLE


def test_answer_is_shared_only_on_the_second_request():
    t = started()
    assert t.decide("just tell me").move is Move.WORKED_EXAMPLE
    d = t.decide("please just tell me the answer")
    assert d.move is Move.SHARE_ANSWER
    assert d.stage is Stage.OWN_WORDS      # and understanding is checked after


def test_refusing_the_answer_is_not_asking_for_it():
    t = started()
    t.decide("just tell me")
    for message in ["don't give me the answer", "No answers please",
                    "don\u2019t just tell me"]:
        assert t.decide(message).move not in REVEALING_MOVES, message
    assert t.decide("ok, just tell me").move is Move.WORKED_EXAMPLE


def test_graded_work_never_reveals_anything():
    t = started(graded=True)
    for message in ["just tell me"] * 4 + ["What is a centroid?",
                                           "What is the answer?"]:
        assert t.decide(message).move not in REVEALING_MOVES, message


def test_facts_are_given_but_exercises_are_not():
    assert started().decide("What is a centroid?").move is Move.GIVE_FACT
    for message in ["What is the answer to question 3?",
                    "What is the distance from (0,0) to (3,4)?"]:
        assert started().decide(message).move not in REVEALING_MOVES


def test_instructions_guard_the_answer():
    t = started()
    guard = "Do not reveal any answer"
    assert guard in t.decide("just tell me").instructions()
    assert guard not in t.decide("just tell me").instructions()


# --- meeting them where they are --------------------------------------------

def test_a_new_kind_of_explanation_when_one_does_not_land():
    t = started()
    seen = [t.decide(f"I don't get part {n}").explain_with
            for n in ("one", "two", "three")]
    assert seen == [Explain.PICTURE, Explain.COMPARISON, Explain.CODE]
    assert t.decide("still confused").explain_with is not Explain.CODE


def test_learner_can_ask_for_a_kind():
    assert started().decide("can you draw it?").explain_with \
        is Explain.PICTURE


def test_next_problem_starts_with_what_worked():
    t = started()
    t.decide("can you show me code?")
    t.decide("3", Assessment.RIGHT_STEP)
    t.new_problem()
    assert t.decide("How do I pick K?").explain_with is Explain.CODE


def test_two_misses_show_the_method_and_one_gets_a_hint():
    t = started()
    assert t.decide("9", Assessment.WRONG).move is Move.HINT
    assert t.decide("6", Assessment.WRONG).move is Move.WORKED_EXAMPLE


def test_similar_fill_in_answers_are_not_repeats():
    t = started()
    t.decide("the distance is 3", Assessment.RIGHT_STEP)
    d = t.decide("the distance is 5", Assessment.RIGHT_STEP)
    assert d.move is Move.NEXT_STEP
    assert d.explain_with is Explain.TINY_EXAMPLE


def test_levers_never_reach_the_answer():
    t = started()
    for _ in range(6):
        d = t.decide("shift down")
    assert d.move is Move.WORKED_EXAMPLE
    assert t.decide("shift up").move is Move.SMALLER_STEP


def test_held_lever_lasts_until_back_to_normal():
    t = CognitiveThrottle()
    t.decide("shift down for this conversation")
    assert t.decide("How do I pick K?").move is Move.HINT
    t.decide("back to normal")
    assert t.decide("And the scaling part?").move is Move.ASK


# --- divergent thinking ------------------------------------------------------

def test_a_different_path_is_explored_not_corrected():
    t = started()
    t.decide("9", Assessment.WRONG)
    d = t.decide("I'd sort the points by angle", Assessment.DIFFERENT_PATH)
    assert d.move is Move.EXPLORE
    # It also clears the miss count, so one later miss is just one miss.
    assert t.decide("7", Assessment.WRONG).move is Move.HINT


def test_what_if_is_noticed_without_a_judgment():
    assert started().decide("What if we start at random?").move \
        is Move.EXPLORE


def test_asking_for_another_explanation_is_not_an_idea_of_their_own():
    d = started().decide("can you explain it another way?")
    assert d.move is Move.SMALLER_STEP
    assert d.explain_with is Explain.PICTURE
    assert started().decide("I did it another way").move is Move.EXPLORE


# --- checking understanding ---------------------------------------------------

def reached_answer():
    t = started()
    d = t.decide("the starting centers change it", Assessment.RIGHT_ANSWER)
    assert d.move is Move.ASK_OWN_WORDS
    return t


def test_clumsy_wording_still_moves_on_to_the_new_case():
    d = reached_answer().decide("where you start kinda matters")
    assert d.move is Move.ASK_NEW_CASE


def test_the_new_case_decides():
    t = reached_answer()
    t.decide("where you start kinda matters")
    d = t.decide("same groups every time", Assessment.WRONG)
    assert (d.move, d.stage) == (Move.HINT, Stage.NEW_CASE)
    d = t.decide("one part done", Assessment.RIGHT_STEP)
    assert (d.move, d.stage) == (Move.NEXT_STEP, Stage.NEW_CASE)
    d = t.decide("it could change", Assessment.RIGHT_ANSWER)
    assert (d.move, d.stage) == (Move.WRAP_UP, Stage.UNDERSTOOD)


def test_a_break_does_not_skip_a_check():
    t = started()
    d = t.decide("it depends on the start. I'm exhausted",
                     Assessment.RIGHT_ANSWER)
    assert d.move is Move.REST
    assert t.decide("ok I'm back").move is Move.ASK_OWN_WORDS


def test_a_new_problem_starts_after_understanding():
    t = reached_answer()
    t.decide("where you start kinda matters")
    t.decide("it could change", Assessment.RIGHT_ANSWER)
    assert t.decide("How do I pick K?").stage is Stage.WORKING


# --- CAB bridge + pitfalls ---------------------------------------------------

def test_cab_interpretation_covers_spectrum():
    assert "substitution" in cab_interpretation(False, False)
    assert "frustration" in cab_interpretation(False, True)
    assert "struggle" in cab_interpretation(True, True)
    assert "independent" in cab_interpretation(True, False)


def test_flag_pitfalls():
    hits = flag_pitfalls(
        "It worked for me, and I've already spent too much to quit now")
    assert "anecdote_as_data" in hits
    assert "sunk_cost" in hits


def test_data_science_pitfalls():
    assert "p_hacking" in flag_pitfalls("I kept testing until it worked")
    assert "mishandled_censoring" in flag_pitfalls(
        "I dropped the censored patients")
    assert "kaplan_meier_misread" in flag_pitfalls("the curve proves it")


def test_proportional_hazards_flag_clears_once_checked():
    flag = "unchecked_proportional_hazards"
    assert flag in flag_pitfalls("I ran a Cox model")
    assert flag not in flag_pitfalls(
        "I ran a Cox model and checked the assumption")


def test_pitfalls_become_a_question_not_a_lecture():
    d = started().decide("I kept testing until it was significant")
    assert "p hacking" in d.instructions()
    assert "spot it themselves" in d.instructions()
    assert "thinking trap" not in started().decide("3").instructions()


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
