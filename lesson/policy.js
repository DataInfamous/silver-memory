// The Cognitive Throttle's decision steps, for the browser.
// This mirrors cognitive_throttle.py function by function.
// tests/test_lesson_page.py checks that both make the same decisions.

const KINDS = Object.keys(WORDS.EXPLAIN);
const isRight = a => a === "right_step" || a === "right_answer";

function hasPhrase(text, phrases) {
  return phrases.some(p => {
    const safe = p.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    return new RegExp("(^|\\W)" + safe + "(?!\\w)").test(text);
  });
}

function wordSet(text) {
  return new Set(text.toLowerCase().match(/[a-z0-9']+/g) || []);
}

function jaccard(a, b) {
  const x = wordSet(a), y = wordSet(b);
  if (!x.size || !y.size) return 0;
  const shared = [...x].filter(w => y.has(w)).length;
  return shared / (x.size + y.size - shared);
}

function plain(message) {
  return message.toLowerCase().replaceAll("\u2019", "'");
}

function readMessage(message, earlier) {
  const text = plain(message);
  const matches = name => new RegExp(WORDS[name]).test(text);
  const otherWay = matches("OTHER_WAY_RE");
  const refuses = matches("NO_ANSWER_RE");
  return {
    attempt: hasPhrase(text, WORDS.ATTEMPT_MARKERS)
      || text.includes("=") || text.includes("```"),
    frustrated: hasPhrase(text, WORDS.FRUSTRATION_PHRASES),
    tired: hasPhrase(text, WORDS.TIRED_PHRASES),
    stalled: hasPhrase(text, WORDS.STALL_PHRASES),
    repeated: otherWay || hasPhrase(text, WORDS.REPEAT_PHRASES)
      || (text.includes("?") && earlier.some(old => jaccard(text, old) >= 0.45)),
    wantsAnswer: matches("WANTS_ANSWER_RE") && !refuses,
    refusesAnswer: refuses,
    shortOnTime: hasPhrase(text, WORDS.TIME_PRESSURE_PHRASES),
    lookup: matches("LOOKUP_RE") && !/\d/.test(text),
    ownIdea: hasPhrase(text, WORDS.OWN_IDEA_PHRASES) && !otherWay,
    lever: hasPhrase(text, ["shift down"]) ? "down"
      : hasPhrase(text, ["shift up"]) ? "up" : null,
    holdLever: hasPhrase(text, WORDS.LEVER_HOLD_PHRASES),
    resetLever: hasPhrase(text, WORDS.BACK_TO_NORMAL_PHRASES),
    kind: Object.keys(WORDS.KIND_REQUESTS)
      .find(k => hasPhrase(text, WORDS.KIND_REQUESTS[k])) || null,
  };
}

function flagPitfalls(message) {
  const text = plain(message);
  const hits = Object.keys(WORDS.PITFALLS)
    .filter(name => hasPhrase(text, WORDS.PITFALLS[name]));
  if (hasPhrase(text, WORDS.PH_ANALYSIS_MARKERS)
      && !hasPhrase(text, WORDS.PH_CHECK_MARKERS)) {
    hits.push("unchecked_proportional_hazards");
  }
  return hits;
}

const needsHelp = r => r.frustrated || r.tired || r.stalled || r.repeated
  || r.wantsAnswer || r.shortOnTime || r.lookup || r.lever !== null
  || r.kind !== null || r.ownIdea;

function triage(attempt, frustrated) {
  if (attempt) return frustrated ? "HINT" : "CHECK_WORK";
  return frustrated ? "SMALLER_STEP" : "ASK";
}

// The learner's state is plain data, so the page can save and restore it.
function newLearner(graded = false) {
  const s = { graded, heldLever: null,
              worked: Object.fromEntries(KINDS.map(k => [k, 0])) };
  return newProblem(s);
}

function newProblem(s) {
  const best = Math.max(...KINDS.map(k => s.worked[k]));
  const kind = KINDS.find(k => s.worked[k] === best);
  return Object.assign(s, { stage: "working", asked: false, earlier: [],
    answerRequests: 0, wrongInARow: 0, lastMove: "ASK",
    explainWith: kind, tried: [kind] });
}

function enter(s, stage) {
  Object.assign(s, { stage, asked: false, answerRequests: 0, wrongInARow: 0 });
}

function updateProgress(s, r, a) {
  if (isRight(a)) { s.wrongInARow = 0; s.worked[s.explainWith] += 1; }
  else if (a === "wrong") s.wrongInARow += 1;
  else if (a === "different_path") s.wrongInARow = 0;

  if (s.stage === "working") {
    if (a === "right_answer") enter(s, "own_words");
  } else if (!s.asked) {
    return;
  } else if (s.stage === "own_words") {
    if (isRight(a) || (a === "not_judged" && !needsHelp(r))) enter(s, "new_case");
  } else if (s.stage === "new_case") {
    if (a === "right_answer") enter(s, "understood");
  }
}

function updateExplanation(s, r, a) {
  if (r.kind) {
    s.explainWith = r.kind;
  } else if (s.earlier.length && !isRight(a)
             && (r.frustrated || r.repeated || s.wrongInARow >= 2)) {
    let untried = KINDS.filter(k => !s.tried.includes(k));
    if (!untried.length) {
      s.tried = [];
      untried = KINDS.filter(k => k !== s.explainWith);
    }
    s.explainWith = untried[0];
  }
  if (!s.tried.includes(s.explainWith)) s.tried.push(s.explainWith);
}

function withLever(s, move, r, why) {
  const lever = r.lever || s.heldLever;
  if (!lever) return [move, why];
  if (!WORDS.LADDER.includes(move)) move = "HINT";
  const rung = WORDS.LADDER.indexOf(move) + (lever === "up" ? 1 : -1);
  const top = WORDS.LADDER.length - 1;
  return [WORDS.LADDER[Math.max(0, Math.min(rung, top))], `${why}, then shift ${lever}`];
}

function chooseMove(s, r, a) {
  if (r.resetLever) s.heldLever = null;
  else if (r.lever && r.holdLever) s.heldLever = r.lever;
  if (r.refusesAnswer) s.answerRequests = 0;

  if (r.tired) return ["REST", "tired: lower the effort, keep the thinking"];
  if (r.wantsAnswer) {
    s.answerRequests += 1;
    if (s.graded) return ["WORKED_EXAMPLE", "graded work: never the answer"];
    if (s.answerRequests >= 2) return ["SHARE_ANSWER", "asked again after strong help"];
    return ["WORKED_EXAMPLE", "first request: strongest help first"];
  }
  if (r.lookup && !s.graded) return ["GIVE_FACT", "a definition or formula, not the exercise"];
  if (s.wrongInARow >= 2) return ["WORKED_EXAMPLE", "two misses in a row: show the method"];
  if (a === "wrong") return withLever(s, "HINT", r, "a miss");
  if (s.stage === "understood") return ["WRAP_UP", "used the idea correctly on a new case"];

  const justEntered = ["own_words", "new_case"].includes(s.stage) && !s.asked;
  if (a === "right_step" && ["working", "new_case"].includes(s.stage) && !justEntered) {
    return ["NEXT_STEP", "right step, more to go"];
  }
  if (a === "different_path" || (r.ownIdea && a === "not_judged")) {
    return ["EXPLORE", "their own idea: test it, don't redirect it"];
  }
  if (justEntered && (isRight(a) || !needsHelp(r))) {
    return s.stage === "own_words" ? ["ASK_OWN_WORDS", "reached the answer"]
      : ["ASK_NEW_CASE", "the new case shows understanding"];
  }
  if (r.shortOnTime) return ["WORKED_EXAMPLE", "short on time: strongest help"];
  if (r.stalled || r.repeated) return withLever(s, "SMALLER_STEP", r, "stuck: needs structure");
  if (r.lever && !r.attempt && !r.frustrated) return withLever(s, s.lastMove, r, "lever pulled");
  const yes = b => b ? "True" : "False";
  return withLever(s, triage(r.attempt, r.frustrated), r,
    `attempt=${yes(r.attempt)}, frustrated=${yes(r.frustrated)}`);
}

function instructions(d) {
  const lines = [
    `Next move: ${WORDS.MOVES[d.move]}`,
    `If you explain something, use ${WORDS.EXPLAIN[d.explainWith]}.`,
    "Keep it short. Give one step and ask at most one question.",
    "If the learner brought their own picture or comparison, build on that one "
      + "instead. Check their reasoning, not their route: a different method "
      + "that works is a right answer.",
  ];
  if (d.pitfalls.length && d.move !== "REST") {
    lines.push(`Possible thinking trap: ${d.pitfalls.join(", ").replaceAll("_", " ")}. `
      + "If it really applies, make your question one that helps them spot it themselves.");
  }
  if (!WORDS.REVEALING.includes(d.move)) {
    lines.push("Do not reveal any answer the learner has not reached yet.");
  }
  return lines.join("\n");
}

// Returns the decision and changes s, the learner's state.
function decide(s, message, assessment = "not_judged") {
  if (s.stage === "understood") newProblem(s);
  const r = readMessage(message, s.earlier);
  updateProgress(s, r, assessment);
  updateExplanation(s, r, assessment);
  const [move, why] = chooseMove(s, r, assessment);
  if (move === "SHARE_ANSWER") enter(s, "own_words");
  if (["SHARE_ANSWER", "ASK_OWN_WORDS", "ASK_NEW_CASE"].includes(move)) s.asked = true;
  s.earlier.push(message);
  s.lastMove = move;
  return { move, why, stage: s.stage, explainWith: s.explainWith,
           pitfalls: flagPitfalls(message) };
}
