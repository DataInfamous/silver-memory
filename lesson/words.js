// Made by sync_words.py. Edit cognitive_throttle.py instead.
const WORDS = {
 "TIRED_PHRASES": [
  "can't do this",
  "cant do this",
  "cannot do this",
  "can not do this",
  "brain is broke",
  "brain is broken",
  "brain is fried",
  "brain's fried",
  "exhausted",
  "overwhelmed",
  "can't think",
  "cant think",
  "no energy",
  "running on empty",
  "shutting down",
  "done for today",
  "too tired",
  "this is too much"
 ],
 "STALL_PHRASES": [
  "don't know where to start",
  "dont know where to start",
  "do not know where to start",
  "where do i start",
  "where do i even start",
  "can't start",
  "cant start",
  "stuck at the start",
  "stuck on the first step",
  "no idea where to begin"
 ],
 "FRUSTRATION_PHRASES": [
  "i don't get",
  "i dont get",
  "doesn't make sense",
  "doesnt make sense",
  "don't understand",
  "dont understand",
  "confused",
  "frustrated",
  "frustrating",
  "annoying",
  "still stuck",
  "still doesn't work",
  "still doesnt work",
  "why won't",
  "why wont",
  "this makes no sense",
  "hate this",
  "ugh",
  "don't get it",
  "dont get it",
  "don't get this",
  "do not get",
  "do not understand",
  "i'm lost",
  "im lost"
 ],
 "ATTEMPT_MARKERS": [
  "i tried",
  "i've tried",
  "ive tried",
  "i think",
  "i thought",
  "because",
  "so that means",
  "my approach",
  "my guess",
  "i got",
  "i wrote",
  "here's my",
  "heres my",
  "here is my",
  "stuck on",
  "stuck at",
  "my work",
  "my answer",
  "i figured",
  "so far i",
  "i ran",
  "i split",
  "i checked",
  "i used",
  "i did",
  "i found",
  "i calculated",
  "i tested",
  "i compared",
  "i ended up",
  "when i"
 ],
 "TIME_PRESSURE_PHRASES": [
  "hurry",
  "quickly",
  "asap",
  "in a rush",
  "running late",
  "deadline",
  "minutes left",
  "before my shift",
  "before my meeting",
  "due at",
  "due in",
  "no time"
 ],
 "REPEAT_PHRASES": [
  "say that again",
  "repeat that",
  "what did you say",
  "again please",
  "can you repeat",
  "you already said",
  "i asked already"
 ],
 "LEVER_HOLD_PHRASES": [
  "for this thread",
  "for this conversation",
  "until i say",
  "keep it there"
 ],
 "BACK_TO_NORMAL_PHRASES": [
  "back to normal",
  "reset the throttle",
  "normal mode"
 ],
 "OWN_IDEA_PHRASES": [
  "what if",
  "another way",
  "a different way",
  "reminds me",
  "is it like",
  "it's like",
  "could we also",
  "could you also",
  "what about"
 ],
 "PH_ANALYSIS_MARKERS": [
  "cox",
  "hazard ratio",
  "proportional hazards"
 ],
 "PH_CHECK_MARKERS": [
  "schoenfeld",
  "checked the assumption",
  "check the assumption",
  "tested the assumption",
  "test the assumption",
  "assumption holds",
  "verified the assumption",
  "ph assumption"
 ],
 "PITFALLS": {
  "correlation_vs_causation": [
   "correlated with",
   "correlation",
   "linked to",
   "associated with",
   "causes",
   "caused by",
   "leads to"
  ],
  "anecdote_as_data": [
   "i know someone who",
   "my friend",
   "worked for me",
   "in my experience",
   "one time i"
  ],
  "sunk_cost": [
   "already spent",
   "already invested",
   "come this far",
   "too late to quit",
   "might as well finish"
  ],
  "cherry_picking": [
   "only the ones that worked",
   "the best example",
   "look at this one result"
  ],
  "survivorship_bias": [
   "all the successful",
   "every winner",
   "people who made it"
  ],
  "p_hacking": [
   "ran it again until",
   "kept testing until",
   "keep testing until",
   "tried several tests",
   "tried a few tests",
   "tried different tests until",
   "tested lots of variables",
   "tested many variables",
   "removed outliers until",
   "until it was significant",
   "until p <",
   "until the p-value"
  ],
  "mishandled_censoring": [
   "dropped the censored",
   "dropping the censored",
   "drop the censored",
   "removed the censored",
   "remove the censored",
   "excluded the censored",
   "exclude the censored",
   "treated censored as events",
   "treated the censored as",
   "ignored the censoring",
   "ignore censoring",
   "dropped patients who left",
   "removed patients who dropped out",
   "excluded dropouts",
   "only patients who finished",
   "only complete cases"
  ],
  "kaplan_meier_misread": [
   "kaplan-meier proves",
   "kaplan meier proves",
   "survival curve proves",
   "curve proves",
   "average survival from the curve",
   "mean survival from the curve",
   "patients die at exactly",
   "the curve shows exactly when"
  ]
 },
 "NO_ANSWER_RE": "\\b(don't|dont|do not|without|not)\\b[\\w ]{0,20}\\b(give|giving|tell|telling|show|showing)\\b[\\w ]{0,12}\\banswer|\\bno answers?\\b|\\b(don't|dont|do not) just (tell|show|give)\\b",
 "WANTS_ANSWER_RE": "\\bjust (tell|answer|show) (me|it)\\b|\\bjust give me the answer\\b|\\b(tell|give|show) me the answer\\b|\\bwhat is the answer\\b|\\bwhat's the answer\\b",
 "LOOKUP_RE": "^\\s*(define\\b|what does [\\w\\- ]+ mean\\b|(what is|what's|whats) (an?\\b|the (formula|definition|name|function|syntax)\\b))",
 "OTHER_WAY_RE": "\\b(explain|say|show|put|try|tell)\\b[\\w ]{0,20}\\b(another|a different|some other) way\\b",
 "KIND_REQUESTS": {
  "PICTURE": [
   "draw it",
   "draw that",
   "picture",
   "sketch",
   "show me a plot",
   "visually"
  ],
  "CODE": [
   "in code",
   "in python",
   "show me code"
  ],
  "COMPARISON": [
   "analogy",
   "compare it to",
   "real life"
  ],
  "TINY_EXAMPLE": [
   "small example",
   "simple example",
   "tiny example",
   "with numbers"
  ]
 },
 "EXPLAIN": {
  "TINY_EXAMPLE": "a tiny example with a few small whole numbers",
  "PICTURE": "a picture or a simple sketch",
  "COMPARISON": "a comparison to something the learner already knows",
  "CODE": "a short piece of code with one blank to fill in"
 },
 "MOVES": {
  "ASK": "Ask one question that points at the main idea. Ask them to predict before they calculate.",
  "HINT": "Credit the part that is right, then give one light hint. Let them make the correction.",
  "SMALLER_STEP": "Break off the smallest piece that gets them moving and ask for only that piece. A fill-in-the-blank works well.",
  "WORKED_EXAMPLE": "Solve a similar problem in full, with different numbers, and say why each step works. Then hand their own problem back to them.",
  "CHECK_WORK": "Say whether their work is right and why. If it is not, point to where to look, and let them fix it.",
  "EXPLORE": "Get curious. Ask how they got there before you judge it, and work with their own picture or comparison. Do not steer them back to the usual method. If the idea breaks down somewhere, help them find where.",
  "NEXT_STEP": "Confirm the step and why it is right, then ask for the next.",
  "REST": "Say that stopping here is fine and save their place in one line. Offer one step that takes a few seconds, and do not push it.",
  "GIVE_FACT": "Give the fact directly. Looking up a definition or a formula is not the thinking being practiced.",
  "SHARE_ANSWER": "They asked again after strong help, so it is their call. Give the answer and explain why it works. Then ask them to say the idea in their own words.",
  "ASK_OWN_WORDS": "Confirm the answer. Ask them to say the idea in their own words. Rough wording, a sketch or an example is fine.",
  "ASK_NEW_CASE": "Give a new case where copying the last answer would not work. Ask what happens and why. Any sound way of showing it counts. Do not grade their wording.",
  "WRAP_UP": "Tell them what they figured out, give the official name for it, and say where it is used."
 },
 "LADDER": [
  "WORKED_EXAMPLE",
  "SMALLER_STEP",
  "HINT",
  "ASK"
 ],
 "REVEALING": [
  "GIVE_FACT",
  "SHARE_ANSWER"
 ]
};
