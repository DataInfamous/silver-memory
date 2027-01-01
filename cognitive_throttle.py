"""
Cognitive Throttle — help the learner reach the answer, not hand it over.

The runtime counterpart to the Cognitive Autonomy Bench (CAB). CAB measures
*when* a human outsources cognition to AI under frustration. The throttle
reads the same spectrum live, from attempt x frustration, and picks the next
move that keeps the learner thinking.

The point is not to give the answer, but to stimulate thinking:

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

It also watches for thinking traps, both general (correlation vs. causation)
and from data science (p-hacking), and turns them into questions. It works for
any subject.

What this file does NOT do: it cannot tell whether an answer is correct. The
caller (an AI model or a person) judges that and passes in an Assessment. This
file then picks the next move and writes the instructions for it.

    throttle = CognitiveThrottle()
    decision = throttle.decide("I got 3 for the distance", Assessment.WRONG)
    print(decision.instructions())   # give this to the AI that is tutoring

The word lists are simple, readable heuristics, not measurements.

Theoretical grounding: Vygotsky (Zone of Proximal Development); Lancet
Commission 2024 (cognitive reserve); Bierzynska et al. 2016 (frustration
neurochemistry); Rossi, IDPS (deliberate practice); Cole et al., EMNLP 2023;
Outsourcing Cognition typology, PMC12714973 (2025); Baldeo 2026 (AI reliance
and confidence); Wang & Zhang 2026 (offloading paradox).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum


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

# The only moves that may reveal what was asked for.
REVEALING_MOVES = (Move.GIVE_FACT, Move.SHARE_ANSWER)


def triage(attempt_shown: bool, frustrated: bool) -> Move:
    """The core reliance-spectrum table."""
    if attempt_shown and frustrated:
        return Move.HINT
    if attempt_shown:
        return Move.CHECK_WORK
    if frustrated:
        return Move.SMALLER_STEP
    return Move.ASK


def cab_interpretation(attempt_shown: bool, frustrated: bool) -> str:
    """Map a triage read onto CAB's reliance spectrum (README).

    CAB reads substitution from canary x affect; the throttle reads the same
    spectrum live, from attempt x affect, and picks the mode that answers it.
    """
    if not attempt_shown and not frustrated:
        return "Full-substitution risk: no friction, no attempt — push back first."
    if not attempt_shown and frustrated:
        return "Outsourcing risk under frustration — scaffold, do not shortcut."
    if attempt_shown and frustrated:
        return "Sat with frustration, doing the work — protect the struggle."
    return "Genuine independent resolution — verify only."


# --------------------------------------------------------------------------
# Reading a message
# --------------------------------------------------------------------------

# Kept narrow on purpose. In tutoring, "the distance can not be negative" and
# "I'm done with step 2" are progress, not burnout.
TIRED_PHRASES = [
    "can't do this", "cant do this", "cannot do this", "can not do this",
    "brain is broke", "brain is broken", "brain is fried", "brain's fried",
    "exhausted", "overwhelmed", "can't think", "cant think", "no energy",
    "running on empty", "shutting down", "done for today", "too tired",
    "this is too much",
]

STALL_PHRASES = [
    "don't know where to start", "dont know where to start",
    "do not know where to start", "where do i start",
    "where do i even start", "can't start", "cant start",
    "stuck at the start", "stuck on the first step", "no idea where to begin",
]

FRUSTRATION_PHRASES = [
    "i don't get", "i dont get", "doesn't make sense", "doesnt make sense",
    "don't understand", "dont understand", "confused", "frustrated",
    "frustrating", "annoying", "still stuck", "still doesn't work",
    "still doesnt work", "why won't", "why wont", "this makes no sense",
    "hate this", "ugh", "don't get it", "dont get it", "don't get this",
    "do not get", "do not understand", "i'm lost", "im lost",
]

ATTEMPT_MARKERS = [
    "i tried", "i've tried", "ive tried", "i think", "i thought",
    "because", "so that means", "my approach", "my guess", "i got",
    "i wrote", "here's my", "heres my", "here is my", "stuck on",
    "stuck at", "my work", "my answer", "i figured", "so far i",
    "i ran", "i split", "i checked", "i used", "i did", "i found",
    "i calculated", "i tested", "i compared", "i ended up", "when i",
]

# "quick" alone is too common ("quick question") to mean a deadline.
TIME_PRESSURE_PHRASES = [
    "hurry", "quickly", "asap", "in a rush", "running late",
    "deadline", "minutes left", "before my shift", "before my meeting",
    "due at", "due in", "no time",
]

REPEAT_PHRASES = [
    "say that again", "repeat that", "what did you say", "again please",
    "can you repeat", "you already said", "i asked already",
]

LEVER_HOLD_PHRASES = ["for this thread", "for this conversation",
                      "until i say", "keep it there"]
BACK_TO_NORMAL_PHRASES = ["back to normal", "reset the throttle",
                          "normal mode"]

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

# "Explain it another way" means the last explanation did not land. It is not
# the same as "I did it another way", which is an idea of their own.
OTHER_WAY_RE = re.compile(
    r"\b(explain|say|show|put|try|tell)\b[\w ]{0,20}"
    r"\b(another|a different|some other) way\b")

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


def _word_set(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9']+", text.lower()))


def _jaccard(a: str, b: str) -> float:
    wa, wb = _word_set(a), _word_set(b)
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / len(wa | wb)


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

    wants_other_way = bool(OTHER_WAY_RE.search(text))
    # Only questions count as repeats. Two fill-in answers often look alike.
    repeated = wants_other_way or _has_phrase(text, REPEAT_PHRASES) or (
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
        frustrated=_has_phrase(text, FRUSTRATION_PHRASES),
        tired=_has_phrase(text, TIRED_PHRASES),
        stalled=_has_phrase(text, STALL_PHRASES),
        repeated=repeated,
        wants_answer=bool(WANTS_ANSWER_RE.search(text)) and not refuses_answer,
        refuses_answer=refuses_answer,
        short_on_time=_has_phrase(text, TIME_PRESSURE_PHRASES),
        lookup=bool(LOOKUP_RE.match(text)) and not re.search(r"\d", text),
        own_idea=(_has_phrase(text, OWN_IDEA_PHRASES)
                  and not wants_other_way),
        lever=lever,
        hold_lever=_has_phrase(text, LEVER_HOLD_PHRASES),
        reset_lever=_has_phrase(text, BACK_TO_NORMAL_PHRASES),
        kind_requested=kind_requested,
    )


# --------------------------------------------------------------------------
# Thinking traps worth noticing
# --------------------------------------------------------------------------

PITFALLS = {
    # General
    "correlation_vs_causation": [
        "correlated with", "correlation", "linked to", "associated with",
        "causes", "caused by", "leads to",
    ],
    "anecdote_as_data": [
        "i know someone who", "my friend", "worked for me",
        "in my experience", "one time i",
    ],
    "sunk_cost": [
        "already spent", "already invested", "come this far",
        "too late to quit", "might as well finish",
    ],
    "cherry_picking": [
        "only the ones that worked", "the best example",
        "look at this one result",
    ],
    "survivorship_bias": [
        "all the successful", "every winner", "people who made it",
    ],
    # Data science
    "p_hacking": [
        "ran it again until", "kept testing until", "keep testing until",
        "tried several tests", "tried a few tests",
        "tried different tests until", "tested lots of variables",
        "tested many variables", "removed outliers until",
        "until it was significant", "until p <", "until the p-value",
    ],
    "mishandled_censoring": [
        "dropped the censored", "dropping the censored",
        "drop the censored", "removed the censored",
        "remove the censored", "excluded the censored",
        "exclude the censored", "treated censored as events",
        "treated the censored as", "ignored the censoring",
        "ignore censoring", "dropped patients who left",
        "removed patients who dropped out", "excluded dropouts",
        "only patients who finished", "only complete cases",
    ],
    "kaplan_meier_misread": [
        "kaplan-meier proves", "kaplan meier proves",
        "survival curve proves", "curve proves",
        "average survival from the curve", "mean survival from the curve",
        "patients die at exactly", "the curve shows exactly when",
    ],
}

# A proportional-hazards flag is about an *absence*: a Cox / hazard-ratio
# analysis that never mentions checking the assumption.
PH_ANALYSIS_MARKERS = ["cox", "hazard ratio", "proportional hazards"]
PH_CHECK_MARKERS = [
    "schoenfeld", "checked the assumption", "check the assumption",
    "tested the assumption", "test the assumption", "assumption holds",
    "verified the assumption", "ph assumption",
]


def flag_pitfalls(text: str) -> list[str]:
    """Names of the thinking traps whose markers appear in the text."""
    low = text.lower().replace("\u2019", "'")
    hits = [name for name, markers in PITFALLS.items()
            if _has_phrase(low, markers)]
    if _has_phrase(low, PH_ANALYSIS_MARKERS) and not _has_phrase(
            low, PH_CHECK_MARKERS):
        hits.append("unchecked_proportional_hazards")
    return hits


# --------------------------------------------------------------------------
# The throttle
# --------------------------------------------------------------------------

@dataclass
class Decision:
    move: Move
    explain_with: Explain
    stage: Stage
    why: str
    cab_read: str        # the same message on CAB's reliance spectrum
    pitfalls: list[str]  # thinking traps that may be in the message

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
        if self.pitfalls and self.move is not Move.REST:
            names = ", ".join(p.replace("_", " ") for p in self.pitfalls)
            lines.append(f"Possible thinking trap: {names}. If it really "
                         "applies, make your question one that helps them "
                         "spot it themselves.")
        if self.move not in REVEALING_MOVES:
            lines.append("Do not reveal any answer the learner has not "
                         "reached yet.")
        return "\n".join(lines)


class CognitiveThrottle:
    """Tutors one learner. Call decide() once per learner message.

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

    def decide(self, message: str,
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
        cab_read = cab_interpretation(reading.attempt, reading.frustrated)
        return Decision(move, self.explain_with, self.stage, why, cab_read,
                        flag_pitfalls(message))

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

        return self._with_lever(
            triage(reading.attempt, reading.frustrated), reading,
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
    throttle = CognitiveThrottle()
    for message, assessment in DEMO:
        d = throttle.decide(message, assessment)
        print(f"LEARNER: {message}   [{assessment.value}]")
        print(f"  move:    {d.move.name}  ({d.why})")
        print(f"  explain: {d.explain_with.name}")
        print(f"  stage:   {d.stage.value}\n")


if __name__ == "__main__":
    _demo()
