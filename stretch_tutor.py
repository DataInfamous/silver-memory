"""
Stretch Tutor — help the learner reach the answer, instead of handing it over.

Built on the Cognitive Throttle. The throttle asks "how much friction should
this reply have?" This tutor asks "what is the next thing that gets the
learner thinking?" It reuses the throttle's attempt x frustration table and
adds four things:

1. Thinking is the default. Tiredness, a deadline or "just tell me" change
   how big the next step is. None of them leads straight to the answer.
2. It meets the learner where they are. When an explanation does not land, it
   tries another kind (a tiny example, a picture, a comparison, code) and
   starts the next problem with the kind that has worked most often.
3. It makes room for divergent thinking. An unexpected route, comparison or
   question is explored and tested on its merits. It is not a mistake, and the
   learner is not steered back to the path the tutor had in mind.
4. It checks understanding. The learner says the idea in their own words, then
   uses it on a new case. The new case is what decides. Clumsy wording is
   never counted as a lack of understanding.

What this file does NOT do: it cannot tell whether an answer is correct. The
caller (an AI model or a person) judges that and passes in an Assessment. This
file then picks the next move and writes the instructions for it.

    tutor = StretchTutor()
    decision = tutor.respond_to("I got 3 for the distance", Assessment.WRONG)
    print(decision.instructions())   # give this to the AI that is tutoring

The word lists are simple, readable heuristics, not measurements.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

from cognitive_throttle import (
    ATTEMPT_MARKERS,
    FRUSTRATION_PHRASES,
    LEVER_HOLD_PHRASES,
    BACK_TO_NORMAL_PHRASES,
    REPEAT_PHRASES,
    STALL_PHRASES,
    TIME_PRESSURE_PHRASES,
    ResponseMode,
    _jaccard,
    triage,
)


# --------------------------------------------------------------------------
# The vocabulary: what the tutor can do, and what it keeps track of
# --------------------------------------------------------------------------

class Assessment(Enum):
    """The caller's judgment of the learner's latest message."""

    NOT_JUDGED = "not_judged"        # A question, a comment, or unclear.
    WRONG = "wrong"
    DIFFERENT_PATH = "different_path"    # Unexpected, so ask about it first.
    RIGHT_STEP = "right_step"        # Correct, but the problem isn't finished.
    RIGHT_ANSWER = "right_answer"    # The main answer, by any sound route.


RIGHT = (Assessment.RIGHT_STEP, Assessment.RIGHT_ANSWER)


class Stage(Enum):
    """Where the learner is on the current problem."""

    WORKING = "working"
    OWN_WORDS = "own_words"      # Reached the answer; now saying it back.
    NEW_CASE = "new_case"        # Now using the idea somewhere new.
    UNDERSTOOD = "understood"


class Explain(Enum):
    """Kinds of explanation, in the order they are tried."""

    TINY_EXAMPLE = "a tiny example with a few small whole numbers"
    PICTURE = "a picture or a simple sketch"
    COMPARISON = "a comparison to something the learner already knows"
    CODE = "a short piece of code with one blank to fill in"


class Move(Enum):
    """What the tutor does next. The value is the instruction for it."""

    ASK = ("Ask one question that points at the main idea. Ask them to "
           "predict before they calculate.")
    HINT = ("Credit the part that is right, then give one light hint. "
            "Let them make the correction.")
    SMALLER_STEP = ("Break off the smallest piece that gets them moving and "
                    "ask for only that piece. A fill-in-the-blank works well.")
    WORKED_EXAMPLE = ("Solve a similar problem in full, with different "
                      "numbers, and say why each step works. Then hand their "
                      "own problem back to them.")
    CHECK_WORK = ("Say whether their work is right and why. If it is not, "
                  "point to where to look, and let them fix it.")
    EXPLORE = ("Get curious. Ask how they got there before you judge it, and "
               "work with their own picture or comparison. Do not steer them "
               "back to the usual method. If the idea breaks down somewhere, "
               "help them find where.")
    NEXT_STEP = "Confirm the step and why it is right, then ask for the next."
    REST = ("Say that stopping here is fine and save their place in one line. "
            "Offer one step that takes a few seconds, and do not push it.")
    GIVE_FACT = ("Give the fact directly. Looking up a definition or a "
                 "formula is not the thinking being practiced.")
    SHARE_ANSWER = ("They asked again after strong help, so it is their call. "
                    "Give the answer and explain why it works. Then ask them "
                    "to say the idea in their own words.")
    ASK_OWN_WORDS = ("Confirm the answer. Ask them to say the idea in their "
                     "own words. Rough wording, a sketch or an example is fine.")
    ASK_NEW_CASE = ("Give a new case where copying the last answer would not "
                    "work. Ask what happens and why. Any sound way of "
                    "showing it counts. Do not grade their wording.")
    WRAP_UP = ("Tell them what they figured out, give the official name for "
               "it, and say where it is used.")


# Most support first. "shift down" moves left and "shift up" moves right.
# Giving the answer is not on the ladder, so no lever can reach it.
SUPPORT_LADDER = [Move.WORKED_EXAMPLE, Move.SMALLER_STEP, Move.HINT, Move.ASK]

# The throttle's four triage modes, translated into moves.
MOVE_FOR_MODE = {
    ResponseMode.PUSH_BACK: Move.ASK,
    ResponseMode.SCAFFOLD: Move.SMALLER_STEP,
    ResponseMode.ENCOURAGE_HINT: Move.HINT,
    ResponseMode.VERIFY: Move.CHECK_WORK,
}

# The only moves that may reveal what was asked for.
REVEALING_MOVES = (Move.GIVE_FACT, Move.SHARE_ANSWER)


# --------------------------------------------------------------------------
# Reading a message
# --------------------------------------------------------------------------

# Narrower than the throttle's exhaustion list. In tutoring, "the distance can
# not be negative" and "I'm done with step 2" are progress, not burnout.
TIRED_PHRASES = [
    "brain is broke", "brain is broken", "brain is fried", "brain's fried",
    "exhausted", "overwhelmed", "can't think", "cant think", "no energy",
    "running on empty", "shutting down", "done for today", "too tired",
    "this is too much",
]

MORE_FRUSTRATION = ["don't get it", "dont get it", "don't get this",
                    "do not get", "do not understand", "i'm lost", "im lost"]

# "quick" alone is too common ("quick question") to mean a deadline.
DEADLINE_PHRASES = [p for p in TIME_PRESSURE_PHRASES if p != "quick"]

NO_ANSWER_RE = re.compile(
    r"\b(don't|dont|do not|without|not)\b[\w ]{0,20}"
    r"\b(give|giving|tell|telling|show|showing)\b[\w ]{0,12}\banswer"
    r"|\bno answers?\b|\b(don't|dont|do not) just (tell|show|give)\b")

WANTS_ANSWER_RE = re.compile(
    r"\bjust (tell|answer|show) (me|it)\b|\bjust give me the answer\b"
    r"|\b(tell|give|show) me the answer\b|\bwhat is the answer\b"
    r"|\bwhat's the answer\b")

# Definitions, formulas and names only. A question with digits in it is
# probably the exercise itself, so it never counts as a lookup.
LOOKUP_RE = re.compile(
    r"^\s*(define\b|what does [\w\- ]+ mean\b|(what is|what's|whats) "
    r"(an?\b|the (formula|definition|name|function|syntax)\b))")

# Signs that the learner is branching off on an idea of their own.
OWN_IDEA_PHRASES = ["what if", "another way", "a different way", "reminds me",
                    "is it like", "it's like", "could we also",
                    "could you also", "what about"]

KIND_REQUESTS = {
    Explain.PICTURE: ["draw it", "draw that", "picture", "sketch",
                      "show me a plot", "visually"],
    Explain.CODE: ["in code", "in python", "show me code"],
    Explain.COMPARISON: ["analogy", "compare it to", "real life"],
    Explain.TINY_EXAMPLE: ["small example", "simple example", "tiny example",
                           "with numbers"],
}


def _has_phrase(text: str, phrases: list[str]) -> bool:
    """True if any phrase appears as whole words ('ugh' is not in 'through')."""
    return any(re.search(rf"(?<!\w){re.escape(p)}(?!\w)", text)
               for p in phrases)


@dataclass
class Reading:
    """What one message tells the tutor."""

    attempt: bool
    frustrated: bool
    tired: bool
    stalled: bool
    repeated: bool
    wants_answer: bool
    refuses_answer: bool
    short_on_time: bool
    lookup: bool
    own_idea: bool
    lever: str | None
    hold_lever: bool
    reset_lever: bool
    kind_requested: Explain | None


def read_message(message: str, earlier: list[str]) -> Reading:
    """Read one message. Short replies are normal here, so length is ignored."""
    text = message.lower().replace("\u2019", "'")   # phones type curly quotes

    # Only questions count as repeats. Two fill-in answers often look alike.
    repeated = _has_phrase(text, REPEAT_PHRASES) or (
        "?" in text and any(_jaccard(text, old) >= 0.45 for old in earlier))

    refuses_answer = bool(NO_ANSWER_RE.search(text))

    lever = None
    if _has_phrase(text, ["shift down"]):
        lever = "down"
    elif _has_phrase(text, ["shift up"]):
        lever = "up"

    kind_requested = None
    for kind, phrases in KIND_REQUESTS.items():
        if _has_phrase(text, phrases):
            kind_requested = kind
            break

    return Reading(
        attempt=(_has_phrase(text, ATTEMPT_MARKERS)
                 or "=" in text or "```" in text),
        frustrated=_has_phrase(text, FRUSTRATION_PHRASES + MORE_FRUSTRATION),
        tired=_has_phrase(text, TIRED_PHRASES),
        stalled=_has_phrase(text, STALL_PHRASES),
        repeated=repeated,
        wants_answer=bool(WANTS_ANSWER_RE.search(text)) and not refuses_answer,
        refuses_answer=refuses_answer,
        short_on_time=_has_phrase(text, DEADLINE_PHRASES),
        lookup=bool(LOOKUP_RE.match(text)) and not re.search(r"\d", text),
        own_idea=_has_phrase(text, OWN_IDEA_PHRASES),
        lever=lever,
        hold_lever=_has_phrase(text, LEVER_HOLD_PHRASES),
        reset_lever=_has_phrase(text, BACK_TO_NORMAL_PHRASES),
        kind_requested=kind_requested,
    )


# --------------------------------------------------------------------------
# The tutor
# --------------------------------------------------------------------------

@dataclass
class Decision:
    move: Move
    explain_with: Explain
    stage: Stage
    why: str

    def instructions(self) -> str:
        """Plain-text instructions for the AI writing the next reply."""
        lines = [
            f"Next move: {self.move.value}",
            f"If you explain something, use {self.explain_with.value}.",
            "Keep it short. Give one step and ask at most one question.",
            "If the learner brought their own picture or comparison, build "
            "on that one instead. Check their reasoning, not their route: a "
            "different method that works is a right answer.",
        ]
        if self.move not in REVEALING_MOVES:
            lines.append("Do not reveal any answer the learner has not "
                         "reached yet.")
        return "\n".join(lines)


class StretchTutor:
    """Tutors one learner. Call respond_to() once per learner message.

    Set graded=True for graded work. The answer is then never shared, however
    many times the learner asks.
    """

    def __init__(self, graded: bool = False) -> None:
        self.graded = graded
        self.times_it_worked = {kind: 0 for kind in Explain}
        self.held_lever: str | None = None
        self.new_problem()

    def new_problem(self) -> None:
        """Start fresh, but remember which kinds of explanation worked."""
        self.stage = Stage.WORKING
        self.stage_question_asked = False   # for OWN_WORDS and NEW_CASE
        self.earlier: list[str] = []
        self.answer_requests = 0
        self.wrong_in_a_row = 0
        self.last_move = Move.ASK
        # max() keeps the first kind when there is a tie.
        self.explain_with = max(Explain, key=self.times_it_worked.get)
        self.tried = {self.explain_with}

    def respond_to(self, message: str,
                   assessment: Assessment = Assessment.NOT_JUDGED) -> Decision:
        """Choose the next move for one learner message."""
        if self.stage is Stage.UNDERSTOOD:
            self.new_problem()

        reading = read_message(message, self.earlier)
        self._update_progress(reading, assessment)
        self._update_explanation(reading, assessment)
        move, why = self._choose_move(reading, assessment)

        if move is Move.SHARE_ANSWER:
            self._enter(Stage.OWN_WORDS)
        if move in (Move.SHARE_ANSWER, Move.ASK_OWN_WORDS, Move.ASK_NEW_CASE):
            self.stage_question_asked = True
        self.earlier.append(message)
        self.last_move = move
        return Decision(move, self.explain_with, self.stage, why)

    # -- step 1: what did the learner just show? ---------------------------

    def _enter(self, stage: Stage) -> None:
        self.stage = stage
        self.stage_question_asked = False
        self.answer_requests = 0
        self.wrong_in_a_row = 0

    def _update_progress(self, reading: Reading,
                         assessment: Assessment) -> None:
        right = assessment in RIGHT
        if right:
            self.wrong_in_a_row = 0
            self.times_it_worked[self.explain_with] += 1
        elif assessment is Assessment.WRONG:
            self.wrong_in_a_row += 1
        elif assessment is Assessment.DIFFERENT_PATH:
            self.wrong_in_a_row = 0

        if self.stage is Stage.WORKING:
            if assessment is Assessment.RIGHT_ANSWER:
                self._enter(Stage.OWN_WORDS)
        elif not self.stage_question_asked:
            return      # They can't have answered a question not yet asked.
        elif self.stage is Stage.OWN_WORDS:
            # An unclear explanation still moves on: the new case decides.
            if right or (assessment is Assessment.NOT_JUDGED
                         and not self._needs_help(reading)):
                self._enter(Stage.NEW_CASE)
        elif self.stage is Stage.NEW_CASE:
            if assessment is Assessment.RIGHT_ANSWER:
                self._enter(Stage.UNDERSTOOD)

    def _just_entered(self) -> bool:
        """True if this stage's question still has to be asked."""
        return (self.stage in (Stage.OWN_WORDS, Stage.NEW_CASE)
                and not self.stage_question_asked)

    @staticmethod
    def _needs_help(r: Reading) -> bool:
        return (r.frustrated or r.tired or r.stalled or r.repeated
                or r.wants_answer or r.short_on_time or r.lookup
                or r.lever is not None or r.kind_requested is not None
                or r.own_idea)

    # -- step 2: which kind of explanation fits? ---------------------------

    def _update_explanation(self, reading: Reading,
                            assessment: Assessment) -> None:
        if reading.kind_requested:
            self.explain_with = reading.kind_requested
        elif self.earlier and assessment not in RIGHT and (
                reading.frustrated or reading.repeated
                or self.wrong_in_a_row >= 2):
            # The last one did not land, so try a kind not used yet.
            untried = [k for k in Explain if k not in self.tried]
            if not untried:
                self.tried = set()
                untried = [k for k in Explain if k is not self.explain_with]
            self.explain_with = untried[0]
        self.tried.add(self.explain_with)

    # -- step 3: what should the tutor do? The first match wins. -----------

    def _choose_move(self, reading: Reading,
                     assessment: Assessment) -> tuple[Move, str]:
        if reading.reset_lever:
            self.held_lever = None
        elif reading.lever and reading.hold_lever:
            self.held_lever = reading.lever
        if reading.refuses_answer:
            self.answer_requests = 0

        if reading.tired:
            return Move.REST, "tired: lower the effort, keep the thinking"

        if reading.wants_answer:
            self.answer_requests += 1
            if self.graded:
                return Move.WORKED_EXAMPLE, "graded work: never the answer"
            if self.answer_requests >= 2:
                return Move.SHARE_ANSWER, "asked again after strong help"
            return Move.WORKED_EXAMPLE, "first request: strongest help first"

        # On graded work, a definition may be the question itself.
        if reading.lookup and not self.graded:
            return Move.GIVE_FACT, "a definition or formula, not the exercise"

        if self.wrong_in_a_row >= 2:
            return Move.WORKED_EXAMPLE, "two misses in a row: show the method"
        if assessment is Assessment.WRONG:
            return self._with_lever(Move.HINT, reading, "a miss")

        if self.stage is Stage.UNDERSTOOD:
            return Move.WRAP_UP, "used the idea correctly on a new case"
        if assessment is Assessment.RIGHT_STEP and self.stage in (
                Stage.WORKING, Stage.NEW_CASE) and not self._just_entered():
            return Move.NEXT_STEP, "right step, more to go"
        if assessment is Assessment.DIFFERENT_PATH or (
                reading.own_idea and assessment is Assessment.NOT_JUDGED):
            return Move.EXPLORE, "their own idea: test it, don't redirect it"
        if self._just_entered() and (assessment in RIGHT
                                     or not self._needs_help(reading)):
            if self.stage is Stage.OWN_WORDS:
                return Move.ASK_OWN_WORDS, "reached the answer"
            return Move.ASK_NEW_CASE, "the new case shows understanding"

        if reading.short_on_time:
            return Move.WORKED_EXAMPLE, "short on time: strongest help"
        if reading.stalled or reading.repeated:
            return self._with_lever(Move.SMALLER_STEP, reading,
                                    "stuck: needs structure")
        if reading.lever and not reading.attempt and not reading.frustrated:
            # A bare lever pull adjusts the help they were just given.
            return self._with_lever(self.last_move, reading, "lever pulled")

        mode = triage(reading.attempt, reading.frustrated)
        return self._with_lever(
            MOVE_FOR_MODE[mode], reading,
            f"attempt={reading.attempt}, frustrated={reading.frustrated}")

    def _with_lever(self, move: Move, reading: Reading,
                    why: str) -> tuple[Move, str]:
        """Apply 'shift up' or 'shift down', one rung at a time."""
        lever = reading.lever or self.held_lever
        if lever is None:
            return move, why
        if move not in SUPPORT_LADDER:
            move = Move.HINT          # the middle of the ladder
        rung = SUPPORT_LADDER.index(move) + (1 if lever == "up" else -1)
        rung = max(0, min(rung, len(SUPPORT_LADDER) - 1))
        return SUPPORT_LADDER[rung], f"{why}, then shift {lever}"


# --------------------------------------------------------------------------
# Demo
# --------------------------------------------------------------------------

DEMO = [
    ("Does K-means always find the same clusters?", Assessment.NOT_JUDGED),
    ("I think the distance from A to C is 9", Assessment.WRONG),
    ("I don't get it", Assessment.NOT_JUDGED),
    ("Oh, 3", Assessment.RIGHT_STEP),
    ("What if we pick the starting centers at random?",
     Assessment.DIFFERENT_PATH),
    ("brain is broke, but dont give answer", Assessment.NOT_JUDGED),
    ("just tell me", Assessment.NOT_JUDGED),
    ("It can change with the starting centers", Assessment.RIGHT_ANSWER),
    ("where you start kinda matters", Assessment.NOT_JUDGED),
    ("New starts could give new groups, so run it a few times",
     Assessment.RIGHT_ANSWER),
]


def _demo() -> None:
    tutor = StretchTutor()
    for message, assessment in DEMO:
        d = tutor.respond_to(message, assessment)
        print(f"LEARNER: {message}   [{assessment.value}]")
        print(f"  move:    {d.move.name}  ({d.why})")
        print(f"  explain: {d.explain_with.name}")
        print(f"  stage:   {d.stage.value}\n")


if __name__ == "__main__":
    _demo()
